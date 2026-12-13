"""Parse VIT FF957 timetable PDFs into canonical timetable records.

The parser reads the division header and slot columns from the first page and
the course/faculty legend from the following pages. It intentionally supports
only the FF957 layout and raises ``TimetableParseError`` with a clear message
when a PDF does not match. Nothing here depends on the process working
directory: callers pass explicit source paths and an output path.

Canonical record fields are exposed in ``CANONICAL_FIELDS`` and validated by
``validate_record`` before being returned.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import IO

import pdfplumber


DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DAY_ORDER = {day: index for index, day in enumerate(DAY_NAMES)}
REPO_ROOT = Path(__file__).resolve().parent

CANONICAL_FIELDS = (
    "academic_year",
    "term",
    "campus",
    "branch",
    "division",
    "lab_batch",
    "language_group",
    "day_of_week",
    "start_time",
    "end_time",
    "subject",
    "subject_code",
    "faculty",
    "room",
    "slot_type",
)

SLOT_TYPES = ("Lecture", "Lab", "Tutorial")

# Example legend lines:
#   1 20422 SLG( MRS. SHRUTI LAXMIKANT GORE) Theory IKS - ES26107 - Indian Knowledge System
#   Visiting_05 IS( Irfan Shaikh) Theory LENG - ES26108A - Language-English
LEGEND_PATTERN = re.compile(
    r"^\s*(?:\d+\s+)*(?:Visiting_\d+\s+)?"
    r"([A-Za-z]{2,4})\(\s*([^)]+)\)\s+"
    r"(\w+)\s+([A-Z0-9]+)\s*-\s*([A-Z]{2}\d{5}[A-Z]?)\s*-\s*(.+?)\s*$"
)

DIVISION_PATTERN = re.compile(
    r"Division\s*:\s*(?:First\s*Year\s*-\s*)?([A-Za-z0-9&]+)-([A-Za-z0-9]+)",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"Academic\s*Year\s*:\s*([0-9]{4}-[0-9]{2,4})", re.IGNORECASE)
TERM_PATTERN = re.compile(r"Semester\s*:\s*([A-Za-z0-9-]+)", re.IGNORECASE)
CAMPUS_PATTERN = re.compile(r"Campus\s*:\s*([A-Za-z0-9 ._-]+)", re.IGNORECASE)

TYPE_WORDS = {"theory", "lab", "tuto", "tutorial", "practical"}
CLOCK_PATTERN = re.compile(r"^\d{2}:\d{2}$")

_WRAP_REPAIRS = (
    ("Knowled ge", "Knowledge"),
    ("Languag e", "Language"),
    ("Enginee ring", "Engineering"),
    ("Engineer ing", "Engineering"),
    ("Program ming", "Programming"),
    ("Quantita tive", "Quantitative"),
    ("Aptitu de", "Aptitude"),
    ("Univer sal", "Universal"),
)


class TimetableParseError(ValueError):
    """Raised when a PDF is unsupported, ambiguous, or produces invalid data."""


def _clean_time(raw: str) -> tuple[str, str]:
    parts = re.findall(r"(\d{1,2}:\d{2})", raw or "")
    if len(parts) < 2:
        return "", ""
    return parts[0].zfill(5), parts[1].zfill(5)


def _repair_wraps(text: str) -> str:
    for broken, fixed in _WRAP_REPAIRS:
        text = text.replace(broken, fixed)
    return text.strip()


def _division_info(table_rows: list[list[str | None]], fallback: Path | str) -> tuple[str, str]:
    for row in table_rows[:4]:
        for cell in row:
            if cell and "Division" in cell:
                match = DIVISION_PATTERN.search(cell)
                if match:
                    return match.group(1).upper(), match.group(2).upper()

    base = os.path.splitext(os.path.basename(str(fallback)))[0]
    if "-" in base:
        branch, division = base.split("-", 1)
        return branch.upper(), division.upper()
    raise TimetableParseError(
        "Could not determine the branch/division. Use a filename like CSDS-C.pdf or "
        "keep the 'Division : ...' header in the PDF."
    )


def _metadata_from_page(pdf, fallback: Path | str) -> dict[str, str | None]:
    text = pdf.pages[0].extract_text() or ""
    year = YEAR_PATTERN.search(text)
    term = TERM_PATTERN.search(text)
    campus = CAMPUS_PATTERN.search(text)
    return {
        "academic_year": year.group(1) if year else None,
        "term": term.group(1) if term else None,
        "campus": campus.group(1).strip() if campus else None,
    }


def extract_legend(pdf) -> tuple[dict[str, str], dict[str, str]]:
    """Read course titles and faculty names from the legend pages."""

    course_map: dict[str, str] = {}
    faculty_map: dict[str, str] = {}

    for page in pdf.pages[1:]:
        text = page.extract_text() or ""
        for line in text.splitlines():
            match = LEGEND_PATTERN.match(line)
            if not match:
                continue
            initials, full_name, _load, short_code, course_code, title = match.groups()
            display = f"{short_code} - {_repair_wraps(title)} ({course_code})"
            course_map[course_code] = display
            course_map[short_code.upper()] = display
            faculty_map[initials.upper()] = f"{initials.upper()} ({full_name.title()})"

    return course_map, faculty_map


def _course_and_batch(
    tokens: list[str],
    joined: str,
    slot_type: str,
    course_map: dict[str, str],
) -> tuple[str, str | None, str | None]:
    # PDF cells often split a course suffix onto its own line ("ES26108" + "A").
    normalized = re.sub(r"\b([A-Z]{2}\d{5})\s+([A-Z])\b", r"\1\2", joined)
    code_match = re.search(r"\b([A-Z]{2}\d{5}[A-Z]?)\b", normalized)
    batch_match = re.search(r"\b(B\d)\b", joined)
    batch = batch_match.group(1) if batch_match and slot_type != "Lecture" else None

    if code_match:
        code = code_match.group(1)
        subject = course_map.get(code) or course_map.get(code[:7]) or code
        return _repair_wraps(subject), code, batch

    candidates = [
        token
        for token in tokens
        if token.lower() not in TYPE_WORDS
        and token.strip("():- ").upper() not in course_map
    ]
    subject = _repair_wraps(candidates[0].strip(":- ")) if candidates else _repair_wraps(tokens[0])
    return subject, None, batch


def _faculty_for_block(tokens: list[str], faculty_map: dict[str, str]) -> str:
    found: list[str] = []
    for token in tokens:
        for word in re.findall(r"\b[A-Za-z]{2,4}\b", token):
            display = faculty_map.get(word.upper())
            if display and display not in found:
                found.append(display)
    return ", ".join(found) if found else "TBA"


def _rooms_for_block(tokens: list[str], faculty_map: dict[str, str]) -> str:
    rooms: list[str] = []
    for token in tokens:
        if token.lower() in TYPE_WORDS:
            continue
        if token.strip("():- ").upper() in faculty_map:
            continue
        cleaned = re.sub(r"\b[A-Z]{2}\d{5}[A-Z]?\b", "", token)
        for room in re.findall(
            r"\b([A-Z]{1,3}-?\d{3,4}|\d{3,4}|CR-?\d+|Lab-?\d+)\b", cleaned, re.IGNORECASE
        ):
            if room not in rooms:
                rooms.append(room)
    return ", ".join(rooms) if rooms else "TBA"


def _slot_type(tokens: list[str]) -> str:
    text = " ".join(tokens).lower()
    if "lab" in text or "practical" in text:
        return "Lab"
    if "tuto" in text:
        return "Tutorial"
    return "Lecture"


def validate_record(record: dict[str, str | None], index: int) -> None:
    """Validate one canonical record; raise with a readable record number."""

    missing = [field for field in CANONICAL_FIELDS if field not in record]
    if missing:
        raise TimetableParseError(f"Record {index}: missing fields: {', '.join(missing)}")

    for field in ("branch", "division", "day_of_week", "start_time", "subject"):
        if not record.get(field):
            raise TimetableParseError(f"Record {index}: '{field}' is required")

    if record["day_of_week"] not in DAY_ORDER:
        raise TimetableParseError(f"Record {index}: invalid day_of_week '{record['day_of_week']}'")

    for field in ("start_time", "end_time"):
        value = record.get(field)
        if value and not CLOCK_PATTERN.match(str(value)):
            raise TimetableParseError(f"Record {index}: '{field}' must use HH:MM")
    if record.get("end_time") and str(record["end_time"]) <= str(record["start_time"]):
        raise TimetableParseError(f"Record {index}: end_time must be later than start_time")

    if record.get("slot_type") not in SLOT_TYPES:
        raise TimetableParseError(f"Record {index}: invalid slot_type '{record.get('slot_type')}'")

    if len(str(record["subject"])) > 200:
        raise TimetableParseError(f"Record {index}: subject exceeds 200 characters")


def _parse_table(
    table: list[list[str | None]],
    metadata: dict[str, str | None],
    branch: str,
    division: str,
    course_map: dict[str, str],
    faculty_map: dict[str, str],
) -> list[dict[str, str | None]]:
    header_index = None
    for index, row in enumerate(table):
        if row and row[0] and "Slot/Day" in row[0]:
            header_index = index
            break
    if header_index is None:
        raise TimetableParseError("Could not find the 'Slot/Day' header row")

    header = table[header_index]
    slot_buckets: list[list] = []
    for column_index in range(1, len(header)):
        cell = header[column_index]
        if cell and ":" in cell:
            start, end = _clean_time(cell)
            if start and end:
                slot_buckets.append([start, end, [column_index]])
        elif slot_buckets:
            slot_buckets[-1][2].append(column_index)
    if not slot_buckets:
        raise TimetableParseError("No time slots were found in the timetable header")

    records: list[dict[str, str | None]] = []
    for row in table[header_index + 1 :]:
        if not row or not row[0]:
            continue
        day = row[0].strip().capitalize()
        if day not in DAY_ORDER or day == "Sunday":
            continue

        hourly_blocks: list[tuple[str, str, list[str]]] = []
        for start, end, columns in slot_buckets:
            tokens: list[str] = []
            for column in columns:
                if column >= len(row) or not row[column]:
                    continue
                for line in row[column].split("\n"):
                    cleaned = _repair_wraps(line)
                    if cleaned:
                        tokens.append(cleaned)
            hourly_blocks.append((start, end, tokens))

        merged: list[dict] = []
        for start, end, tokens in hourly_blocks:
            if not tokens:
                continue
            if merged and merged[-1]["tokens"] == tokens and merged[-1]["end_time"] == start:
                merged[-1]["end_time"] = end
            else:
                merged.append({"start_time": start, "end_time": end, "tokens": tokens})

        for block in merged:
            tokens = block["tokens"]
            joined = " ".join(tokens)
            slot_type = _slot_type(tokens)
            subject, subject_code, lab_batch = _course_and_batch(
                tokens, joined, slot_type, course_map
            )
            records.append(
                {
                    **metadata,
                    "branch": branch,
                    "division": division,
                    "lab_batch": lab_batch,
                    "language_group": None,
                    "day_of_week": day,
                    "start_time": block["start_time"],
                    "end_time": block["end_time"],
                    "subject": subject,
                    "subject_code": subject_code,
                    "faculty": _faculty_for_block(tokens, faculty_map),
                    "room": _rooms_for_block(tokens, faculty_map),
                    "slot_type": slot_type,
                }
            )

    return records


def parse_timetable_pdf(pdf_source: str | Path | IO[bytes]) -> list[dict[str, str | None]]:
    """Parse one FF957 timetable PDF (path or binary file object)."""

    fallback = Path(pdf_source) if isinstance(pdf_source, (str, Path)) else Path("timetable.pdf")
    try:
        with pdfplumber.open(pdf_source) as pdf:
            if not pdf.pages:
                raise TimetableParseError("The uploaded PDF has no pages")

            tables = pdf.pages[0].extract_tables()
            table = next(
                (
                    candidate
                    for candidate in tables
                    if candidate
                    and any(row and row[0] and "Slot/Day" in row[0] for row in candidate)
                ),
                None,
            )
            if table is None:
                raise TimetableParseError(
                    "No FF957 timetable table found on page 1. This PDF layout is unsupported."
                )

            branch, division = _division_info(table, fallback)
            metadata = _metadata_from_page(pdf, fallback)
            course_map, faculty_map = extract_legend(pdf)
            if not course_map:
                raise TimetableParseError(
                    "No course legend found on the pages after page 1. "
                    "Refusing to import ambiguous subject names."
                )
            records = _parse_table(table, metadata, branch, division, course_map, faculty_map)
    except TimetableParseError:
        raise
    except Exception as exc:  # pdfplumber raises a variety of parser errors
        raise TimetableParseError(f"Could not read the timetable PDF: {exc}") from exc

    if not records:
        raise TimetableParseError("The PDF table did not contain any class rows")

    seen: set[tuple[str | None, ...]] = set()
    unique: list[dict[str, str | None]] = []
    for index, record in enumerate(records, start=1):
        validate_record(record, index)
        key = tuple(record[field] for field in CANONICAL_FIELDS)
        if key not in seen:
            seen.add(key)
            unique.append(record)

    unique.sort(
        key=lambda record: (
            DAY_ORDER.get(str(record["day_of_week"]), 99),
            str(record["start_time"]),
            str(record["subject"]),
            str(record.get("lab_batch") or ""),
        )
    )
    return unique


# Backwards-compatible name used by earlier scripts.
def parse_vit_ff957_pdf(pdf_path: str | Path) -> list[dict[str, str | None]]:
    return parse_timetable_pdf(pdf_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Parse FF957 timetable PDFs into JSON")
    parser.add_argument(
        "sources",
        nargs="*",
        type=Path,
        help="PDF files to parse (default: timetables/*.pdf next to this script)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "parsed_classes.json",
        help="JSON output path (default: parsed_classes.json next to this script)",
    )
    args = parser.parse_args()

    sources = args.sources or sorted((REPO_ROOT / "timetables").glob("*.pdf"))
    if not sources:
        parser.error("No timetable PDFs found. Pass one or more PDF paths.")

    all_records: list[dict[str, str | None]] = []
    for source in sources:
        source = source.resolve()
        if not source.is_file():
            parser.error(f"File does not exist: {source}")
        parsed = parse_timetable_pdf(source)
        group = f"{parsed[0]['branch']}-{parsed[0]['division']}" if parsed else "?"
        print(f"Parsed {len(parsed)} classes from {source.name} ({group})")
        all_records.extend(parsed)

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(all_records, handle, indent=2)
    print(f"Saved {len(all_records)} total classes to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
