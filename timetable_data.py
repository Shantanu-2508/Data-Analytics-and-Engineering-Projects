"""Timetable persistence, validation, and cohort queries.

Recurring timetable rows live in their own ``timetable_entries`` table so they
never mix with the existing dated classes/assignments/events in
``ClassSchedule``. The caller owns transactions: stage with
``upsert_timetable`` and commit or roll back afterwards.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, time as time_value, timezone
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import Column, DateTime, Index, Integer, String
from sqlalchemy.orm import Session

import database
from parse_timetable import (
    DAY_NAMES,
    SLOT_TYPES,
    TimetableParseError,
    parse_timetable_pdf,
)


DAY_ORDER = {day: index for index, day in enumerate(DAY_NAMES)}


def _utcnow() -> datetime:
    """Naive UTC timestamp, matching the rest of the SQLite schema."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimetableImportError(ValueError):
    """A user-correctable timetable validation or import error."""


class TimetableEntry(database.Base):
    __tablename__ = "timetable_entries"

    id = Column(Integer, primary_key=True, index=True)
    academic_year = Column(String(16), nullable=False, default="", server_default="")
    term = Column(String(16), nullable=False, default="", server_default="")
    campus = Column(String(32), nullable=True)
    branch = Column(String(16), nullable=False, index=True)
    division = Column(String(16), nullable=False, index=True)
    lab_batch = Column(String(8), nullable=True)
    language_group = Column(String(16), nullable=True)
    day_of_week = Column(String(20), nullable=False)
    start_time = Column(String(5), nullable=False)
    end_time = Column(String(5), nullable=True)
    subject = Column(String(200), nullable=False)
    subject_code = Column(String(16), nullable=True)
    faculty = Column(String(200), nullable=True)
    room = Column(String(120), nullable=True)
    slot_type = Column(String(16), nullable=False, default="Lecture")
    source_file = Column(String(255), nullable=True)
    source_hash = Column(String(64), nullable=True)
    imported_at = Column(DateTime, nullable=False, default=_utcnow)

    __table_args__ = (
        Index("ix_timetable_cohort", "branch", "division", "day_of_week", "start_time"),
        Index("ix_timetable_source", "source_hash"),
    )


def _text(
    value: Any,
    field: str,
    *,
    required: bool = False,
    max_length: int,
    default: str | None = None,
) -> str | None:
    text = "" if value is None else str(value).strip()
    if not text:
        if required:
            raise TimetableImportError(f"'{field}' is required")
        return default
    if len(text) > max_length:
        raise TimetableImportError(f"'{field}' exceeds {max_length} characters")
    return text


def _clock(value: Any, field: str, *, required: bool = False) -> str | None:
    text = "" if value is None else str(value).strip()
    if not text:
        if required:
            raise TimetableImportError(f"'{field}' is required")
        return None
    try:
        parsed = time_value.fromisoformat(text)
    except ValueError as exc:
        raise TimetableImportError(f"'{field}' must use HH:MM") from exc
    if parsed.strftime("%H:%M") != text:
        raise TimetableImportError(f"'{field}' must use HH:MM")
    return text


def normalize_entry(
    record: dict[str, Any],
    *,
    source_file: str | None = None,
    source_hash: str | None = None,
) -> dict[str, Any]:
    """Validate one canonical record and map it to ``TimetableEntry`` columns."""

    if not isinstance(record, dict):
        raise TimetableImportError("Each timetable record must be an object")

    branch = _text(record.get("branch"), "branch", required=True, max_length=16)
    division = _text(record.get("division"), "division", required=True, max_length=16)
    day = _text(record.get("day_of_week"), "day_of_week", required=True, max_length=20)
    if day not in DAY_NAMES:
        raise TimetableImportError(f"'day_of_week' must be one of: {', '.join(DAY_NAMES)}")

    start_time = _clock(record.get("start_time"), "start_time", required=True)
    end_time = _clock(record.get("end_time"), "end_time")
    if end_time and end_time <= start_time:
        raise TimetableImportError("'end_time' must be later than 'start_time'")

    subject = _text(record.get("subject"), "subject", required=True, max_length=200)
    slot_type = _text(record.get("slot_type"), "slot_type", max_length=16, default="Lecture")
    if slot_type not in SLOT_TYPES:
        raise TimetableImportError(f"'slot_type' must be one of: {', '.join(SLOT_TYPES)}")

    return {
        "academic_year": _text(
            record.get("academic_year"), "academic_year", max_length=16, default=""
        ),
        "term": _text(record.get("term"), "term", max_length=16, default=""),
        "campus": _text(record.get("campus"), "campus", max_length=32),
        "branch": branch.upper(),
        "division": division.upper(),
        "lab_batch": _text(record.get("lab_batch"), "lab_batch", max_length=8),
        "language_group": _text(
            record.get("language_group"), "language_group", max_length=16
        ),
        "day_of_week": day,
        "start_time": start_time,
        "end_time": end_time,
        "subject": subject,
        "subject_code": _text(record.get("subject_code"), "subject_code", max_length=16),
        "faculty": _text(record.get("faculty"), "faculty", max_length=200, default="TBA"),
        "room": _text(record.get("room"), "room", max_length=120, default="TBA"),
        "slot_type": slot_type,
        "source_file": _text(source_file, "source_file", max_length=255),
        "source_hash": _text(source_hash, "source_hash", max_length=64),
        "imported_at": _utcnow(),
    }


def _natural_key(record: dict[str, Any]) -> tuple[Any, ...]:
    return (
        record["academic_year"],
        record["term"],
        record["branch"],
        record["division"],
        record["day_of_week"],
        record["start_time"],
        record["subject"],
        record["subject_code"],
        record["lab_batch"],
        record["language_group"],
    )


def _as_filter(column, value):
    return column.is_(None) if value is None else column == value


def _find_existing(db: Session, record: dict[str, Any]) -> TimetableEntry | None:
    query = db.query(TimetableEntry).filter(
        TimetableEntry.academic_year == record["academic_year"],
        TimetableEntry.term == record["term"],
        TimetableEntry.branch == record["branch"],
        TimetableEntry.division == record["division"],
        TimetableEntry.day_of_week == record["day_of_week"],
        TimetableEntry.start_time == record["start_time"],
        TimetableEntry.subject == record["subject"],
    )
    query = query.filter(_as_filter(TimetableEntry.subject_code, record["subject_code"]))
    query = query.filter(_as_filter(TimetableEntry.lab_batch, record["lab_batch"]))
    query = query.filter(_as_filter(TimetableEntry.language_group, record["language_group"]))
    return query.first()


def upsert_timetable(
    db: Session,
    records: Iterable[dict[str, Any]],
    *,
    source_file: str | None = None,
    source_hash: str | None = None,
    apply: bool = True,
    replace: bool = False,
) -> dict[str, Any]:
    """Validate and stage timetable rows; the caller commits or rolls back.

    ``replace`` deletes existing rows for each academic year/term/branch/
    division in the upload before inserting. Existing non-timetable data is
    never touched.
    """

    normalized: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    skipped = 0
    for index, record in enumerate(records, start=1):
        try:
            clean = normalize_entry(record, source_file=source_file, source_hash=source_hash)
        except TimetableImportError as exc:
            raise TimetableImportError(f"Record {index}: {exc}") from exc
        key = _natural_key(clean)
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        normalized.append(clean)

    if not normalized:
        raise TimetableImportError("No timetable rows were provided")

    groups = sorted(
        {
            (record["academic_year"], record["term"], record["branch"], record["division"])
            for record in normalized
        }
    )

    if apply and replace:
        for academic_year, term, branch, division in groups:
            db.query(TimetableEntry).filter(
                TimetableEntry.academic_year == academic_year,
                TimetableEntry.term == term,
                TimetableEntry.branch == branch,
                TimetableEntry.division == division,
            ).delete(synchronize_session=False)

    inserted = 0
    updated = 0
    for record in normalized:
        existing = _find_existing(db, record)
        if existing is None:
            if apply:
                db.add(TimetableEntry(**record))
            inserted += 1
            continue
        updated += 1
        if apply:
            existing.end_time = record["end_time"]
            existing.faculty = record["faculty"]
            existing.room = record["room"]
            existing.slot_type = record["slot_type"]
            existing.source_file = record["source_file"]
            existing.source_hash = record["source_hash"]
            existing.imported_at = record["imported_at"]

    if apply:
        db.flush()

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total": len(normalized),
        "groups": [
            {
                "academic_year": academic_year,
                "term": term,
                "branch": branch,
                "division": division,
            }
            for academic_year, term, branch, division in groups
        ],
    }


def load_records(source: Path) -> list[dict[str, Any]]:
    if source.suffix.lower() == ".pdf":
        return parse_timetable_pdf(source)
    if source.suffix.lower() == ".json":
        try:
            data = json.loads(source.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise TimetableImportError(f"Could not read JSON: {exc}") from exc
        if isinstance(data, dict) and isinstance(data.get("classes"), list):
            data = data["classes"]
        if not isinstance(data, list):
            raise TimetableImportError("JSON must contain a list of timetable records")
        return data
    raise TimetableImportError("Timetable source must be a .pdf or .json file")


def source_digest(source: Path) -> str:
    return hashlib.sha256(source.read_bytes()).hexdigest()


def import_timetable_file(
    db: Session,
    source: Path,
    *,
    apply: bool = True,
    replace: bool = False,
) -> dict[str, Any]:
    source = source.resolve()
    if not source.is_file():
        raise TimetableImportError(f"File does not exist: {source}")
    records = load_records(source)
    return upsert_timetable(
        db,
        records,
        source_file=source.name,
        source_hash=source_digest(source),
        apply=apply,
        replace=replace,
    )


def available_cohorts(db: Session) -> list[dict[str, Any]]:
    """Return every imported cohort dimension with its row count."""

    from sqlalchemy import func

    rows = (
        db.query(
            TimetableEntry.academic_year,
            TimetableEntry.term,
            TimetableEntry.campus,
            TimetableEntry.branch,
            TimetableEntry.division,
            TimetableEntry.lab_batch,
            TimetableEntry.language_group,
            func.count(TimetableEntry.id),
        )
        .group_by(
            TimetableEntry.academic_year,
            TimetableEntry.term,
            TimetableEntry.campus,
            TimetableEntry.branch,
            TimetableEntry.division,
            TimetableEntry.lab_batch,
            TimetableEntry.language_group,
        )
        .order_by(
            TimetableEntry.branch,
            TimetableEntry.division,
            TimetableEntry.lab_batch,
            TimetableEntry.language_group,
        )
        .all()
    )
    return [
        {
            "academic_year": academic_year,
            "term": term,
            "campus": campus,
            "branch": branch,
            "division": division,
            "lab_batch": lab_batch,
            "language_group": language_group,
            "classes": count,
        }
        for academic_year, term, campus, branch, division, lab_batch, language_group, count in rows
    ]


def query_timetable(
    db: Session,
    *,
    branch: str,
    division: str,
    academic_year: str | None = None,
    term: str | None = None,
    campus: str | None = None,
    lab_batch: str | None = None,
    language_group: str | None = None,
    day_of_week: str | None = None,
) -> list[TimetableEntry]:
    """Return entries for one cohort; branch and division are required."""

    branch = (branch or "").strip().upper()
    division = (division or "").strip().upper()
    if not branch or not division:
        raise TimetableImportError("branch and division are required")

    query = db.query(TimetableEntry).filter(
        TimetableEntry.branch == branch,
        TimetableEntry.division == division,
    )
    if academic_year:
        query = query.filter(TimetableEntry.academic_year == academic_year)
    if term:
        query = query.filter(TimetableEntry.term == term)
    if campus:
        query = query.filter(TimetableEntry.campus == campus)
    if day_of_week:
        day = day_of_week.strip().capitalize()
        if day not in DAY_NAMES:
            raise TimetableImportError("day_of_week is not a valid weekday")
        query = query.filter(TimetableEntry.day_of_week == day)
    if lab_batch:
        # Lectures have no batch; a student with B1 sees lectures plus B1 labs.
        query = query.filter(
            (TimetableEntry.lab_batch.is_(None))
            | (TimetableEntry.lab_batch == lab_batch.strip().upper())
        )
    if language_group:
        query = query.filter(
            (TimetableEntry.language_group.is_(None))
            | (TimetableEntry.language_group == language_group.strip().upper())
        )

    rows = query.all()
    rows.sort(
        key=lambda item: (
            DAY_ORDER.get(item.day_of_week, 99),
            item.start_time or "",
            item.subject,
        )
    )
    return rows
