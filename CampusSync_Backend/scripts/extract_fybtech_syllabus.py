"""Extract the FY B.Tech 2026-27 syllabus into a course-oriented JSON catalog.

The PDF is read-only input. The output keeps source page numbers and preserves
the original section text while separating course metadata, outcomes, syllabus,
practical work, projects, and reading lists.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pdfplumber


COURSES = [
    # Semester 1 / Module 1
    ("ES26101", "Linear Algebra", 1, "Module 1", 4, 3, 1, 0, 4, None),
    ("ES26105", "Basics of Engineering", 1, "Module 1", 3, 2, 0, 2, 4, None),
    ("ES26106", "Universal Human Values", 1, "Module 1", 2, 2, 0, 0, 2, None),
    ("ES26107", "Indian Knowledge System", 1, "Module 1", 1, 1, 0, 0, 1, None),
    ("ES26108A", "Language — English", 1, "Module 1", 2, 2, 0, 0, 2, "Semester 1 language choice"),
    ("ES26108B", "Language — German", 1, "Module 1", 2, 2, 0, 0, 2, "Semester 1 language choice"),
    ("ES26108C", "Language — Japanese", 1, "Module 1", 2, 2, 0, 0, 2, "Semester 1 language choice"),
    ("ES26108D", "Language — Chinese", 1, "Module 1", 2, 2, 0, 0, 2, "Semester 1 language choice"),
    ("ES26109", "Student Activity", 1, "Module 1", 2, 2, 0, 0, 2, None),
    ("ES26110", "Induction Training", 1, "Module 1", 0, 0, 0, 0, 0, None),
    # Semester 1 courses listed as common across modules
    ("ES26102", "Engineering Design and Innovation 1", 1, "Semester common", 1, 0, 0, 2, 2, None),
    ("ES26103", "Logic and Quantitative Aptitude I", 1, "Semester common", 2, 2, 0, 0, 2, None),
    ("ES26104", "Programming for Engineers", 1, "Semester common", 4, 2, 0, 4, 6, None),
    # Semester 2 / Module 2
    ("ES26201", "Calculus", 2, "Module 2", 4, 3, 1, 0, 4, None),
    ("ES26205", "Engineering Robotics", 2, "Module 2", 3, 2, 0, 2, 4, None),
    ("ES26206", "Environmental Studies", 2, "Module 2", 3, 3, 0, 0, 3, None),
    ("ES26207", "Design Thinking and Ideation", 2, "Module 2", 2, 2, 0, 0, 2, None),
    ("ES26208A", "Language — FCTC", 2, "Module 2", 2, 2, 0, 0, 2, "Semester 2 language choice"),
    ("ES26208B", "Language — German", 2, "Module 2", 2, 2, 0, 0, 2, "Semester 2 language choice"),
    ("ES26208C", "Language — Japanese", 2, "Module 2", 2, 2, 0, 0, 2, "Semester 2 language choice"),
    ("ES26208D", "Language — Chinese", 2, "Module 2", 2, 2, 0, 0, 2, "Semester 2 language choice"),
    # Semester 2 courses listed as common across modules
    ("ES26202", "Engineering Design and Innovation 2", 2, "Semester common", 1, 0, 0, 2, 2, None),
    ("ES26203", "Logic and Quantitative Aptitude 2", 2, "Semester common", 2, 2, 0, 0, 2, None),
    ("ES26204", "Engineering Problem Solving", 2, "Semester common", 4, 2, 0, 4, 6, None),
    ("ES26209", "Indian Democracy and Constitution", 2, "Semester common", 0, 0, 0, 0, 0, None),
]

DETAIL_PAGES = {
    "ES26101": (6, 8),
    "ES26102": (9, 11),
    "ES26103": (12, 15),
    "ES26104": (16, 22),
    "ES26105": (23, 27),
    "ES26106": (28, 30),
    "ES26107": (31, 33),
    "ES26109": (34, 36),
    "ES26201": (37, 39),
    "ES26202": (40, 42),
    "ES26203": (43, 46),
    "ES26204": (47, 51),
    "ES26205": (52, 54),
    "ES26206": (55, 58),
    "ES26207": (59, 61),
    "ES26209": (62, 63),
}

SECTION_MARKERS = [
    ("Course scheme", re.compile(r"(?mi)^Teaching Scheme\s+Examination Scheme\s*$")),
    ("Prerequisites", re.compile(r"(?mi)^Prerequisites\s*:")),
    ("Course objectives", re.compile(r"(?mi)^Course Objectives\s*:")),
    ("Course outcomes", re.compile(r"(?mi)^Course Outcomes(?:\s*\([^\n]*\))?\s*:")),
    ("Syllabus — Section 1", re.compile(r"(?mi)^Section\s*1\b[^\n]*")),
    ("Syllabus — Section 2", re.compile(r"(?mi)^Section\s*2\b[^\n]*")),
    ("Syllabus — Section I", re.compile(r"(?mi)^Section\s*I\b[^\n]*")),
    ("Syllabus — Section II", re.compile(r"(?mi)^Section\s*II\b[^\n]*")),
    ("Syllabus — Units", re.compile(r"(?mi)^Unit\s+[IVX0-9]+\s*:[^\n]*")),
    ("Tutorials", re.compile(r"(?mi)^List of Tutorials?\s*:?[^\n]*")),
    ("Practical work and assignments", re.compile(r"(?mi)^(?:List of Practical'?s?|Assignments on [^\n]+)\s*:?[^\n]*")),
    ("Activities", re.compile(r"(?mi)^List of Activities\s*:?[^\n]*")),
    ("Project areas", re.compile(r"(?mi)^List of Project areas(?:\s*\([^\n]*\))?\s*:?[^\n]*")),
    ("Textbooks", re.compile(r"(?mi)^Text Books\s*:?[^\n]*")),
    ("Reference books", re.compile(r"(?mi)^Reference Books\s*:?[^\n]*")),
]


def clean_page(text: str) -> str:
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Vishwakarma Institute of Technology Issue"):
            continue
        if stripped.startswith("Structure & Syllabus of DESH,"):
            continue
        lines.append(line.rstrip())
    cleaned = "\n".join(lines)
    cleaned = cleaned.replace("Practical�s", "Practicals")
    cleaned = cleaned.replace("Practical’s", "Practicals")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    return cleaned.strip()


def paragraphs(text: str) -> list[str]:
    """Join PDF line wraps while preserving list entries and unit headings."""
    result: list[str] = []
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        starts_item = bool(
            re.match(
                r"^(?:●|•|\d+[.)]|CO\d+\b|Unit\s+[IVX0-9]+\b|Self[- ]?Study\b|Assignments on\b|List of\b)",
                line,
                re.I,
            )
        )
        topic_heading = bool(
            re.match(r"^[A-Z][A-Za-z0-9 /&'’()–-]{2,80}:\s+\S", line)
        )
        if starts_item or topic_heading or (line.endswith(":") and len(line) < 90):
            result.append(line)
        elif result:
            result[-1] += " " + line
        else:
            result.append(line)
    return [item.strip() for item in result if item.strip()]


def content_sections(course_text: str) -> list[dict[str, Any]]:
    matches: list[tuple[int, int, str]] = []
    has_named_sections = any(
        title.startswith("Syllabus — Section") and pattern.search(course_text)
        for title, pattern in SECTION_MARKERS
    )
    for title, pattern in SECTION_MARKERS:
        if title == "Syllabus — Units" and has_named_sections:
            continue
        found = list(pattern.finditer(course_text))
        # Repeated "Assignments on ..." headings belong to one practice section;
        # repeated Unit headings belong to one syllabus section.
        for match in found[:1] if title in {"Syllabus — Units", "Practical work and assignments"} else found:
            matches.append((match.start(), match.end(), title))
    matches.sort(key=lambda item: item[0])

    unique: list[tuple[int, int, str]] = []
    seen: set[tuple[int, str]] = set()
    for start, end, title in matches:
        key = (start, title)
        if key not in seen:
            unique.append((start, end, title))
            seen.add(key)

    sections = []
    for index, (_start, body_start, title) in enumerate(unique):
        body_end = unique[index + 1][0] if index + 1 < len(unique) else len(course_text)
        items = paragraphs(course_text[body_start:body_end])
        if items:
            sections.append({"title": title, "items": items})
    return sections


def program_outcomes(page_text: str) -> list[dict[str, str]]:
    lines = page_text.splitlines()
    results: list[dict[str, str]] = []
    current_code = ""
    current_text: list[str] = []
    for line in lines:
        match = re.match(r"^\s*(PO\d+)\s*:\s*(.*)$", line)
        if match:
            if current_code:
                results.append({"code": current_code, "description": " ".join(current_text).strip()})
            current_code = match.group(1)
            current_text = [match.group(2).strip()]
        elif current_code:
            current_text.append(line.strip())
    if current_code:
        results.append({"code": current_code, "description": " ".join(current_text).strip()})
    return results


def build_catalog(pdf_path: Path) -> dict[str, Any]:
    with pdfplumber.open(pdf_path) as pdf:
        pages = [clean_page(page.extract_text() or "") for page in pdf.pages]

    records = []
    for code, title, semester, module, credits, lecture, tutorial, practical, total, choice_group in COURSES:
        record: dict[str, Any] = {
            "course_code": code,
            "course_name": title,
            "semester": semester,
            "module": module,
            "credits": credits,
            "lecture_hours_per_week": lecture,
            "tutorial_hours_per_week": tutorial,
            "practical_hours_per_week": practical,
            "total_hours_per_week": total,
            "choice_group": choice_group,
            "details_available": code in DETAIL_PAGES,
            "source_pages": [4],
            "sections": [],
        }
        if code in DETAIL_PAGES:
            first, last = DETAIL_PAGES[code]
            record["source_pages"] = list(range(first, last + 1))
            block = "\n\n".join(pages[first - 1 : last])
            header = re.search(rf"(?mi)^{re.escape(code)}\s*:\s*([^\n]+)", block)
            if header:
                record["source_title"] = header.group(1).strip()
            record["sections"] = content_sections(block)
        else:
            record["structure_note"] = (
                "The supplied PDF lists this course in the course structure, but does not include its detailed syllabus pages."
            )
        records.append(record)

    return {
        "academic_year": "2026-27",
        "program": "F. Y. B. Tech.",
        "department": "Department of Engineering, Sciences & Humanities (DESH)",
        "institute": "Vishwakarma Institute of Technology, Pune",
        "pattern": "A-24",
        "document_title": "NEP Compliant Structure & Syllabus of DESH",
        "source_file": pdf_path.name,
        "source_revision": "Revision 0",
        "issue": "Issue 01, Revision 02, dated 03/07/26 (as printed in the PDF)",
        "source_page_count": len(pages),
        "course_count": len(records),
        "detailed_course_count": sum(1 for row in records if row["details_available"]),
        "program_outcomes": program_outcomes(pages[2]) if len(pages) >= 3 else [],
        "notes": [
            "Course names, codes, semester/module headings, credits, and weekly hours follow the course structure on page 4.",
            "Detailed syllabus sections preserve the source headings and page ranges; wording was not reinterpreted as an official timetable or exam schedule.",
            "Language course variants and Induction Training have structure entries but no detailed syllabus pages in this supplied revision.",
            "The course structure lists one language choice for each semester; the website groups the listed variants as options without assuming a student's selection.",
        ],
        "source_pages": {"course_structure": [4], "program_outcomes": [3]},
        "courses": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Path to the supplied syllabus PDF")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/fybtech_syllabus_2026_27.json"),
        help="Catalog JSON output path",
    )
    args = parser.parse_args()
    if not args.pdf.is_file():
        parser.error(f"PDF not found: {args.pdf}")
    catalog = build_catalog(args.pdf)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {catalog['course_count']} courses ({catalog['detailed_course_count']} detailed) "
        f"from {catalog['source_page_count']} pages to {args.output}"
    )


if __name__ == "__main__":
    main()
