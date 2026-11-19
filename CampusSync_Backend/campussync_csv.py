"""Strict CSV parsing and transactional CampusSync dataset import helpers."""

import csv
import hashlib
import io
import re
import secrets
from datetime import date, datetime, time as time_value, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

import database


MAX_CSV_BYTES = 10 * 1024 * 1024
MAX_CSV_ROWS = 50_000

CSV_HEADERS = {
    "users": ("name", "email", "role", "prn"),
    "classes": ("name", "day_of_week", "time", "room", "item_type", "item_date"),
    "tasks": ("email", "name", "due_date", "priority", "task_type", "reminder_offset", "is_done"),
    "events": ("name", "club_name", "time", "event_date", "duration_minutes", "room"),
    "announcements": ("posted_by", "message"),
}


class CsvImportError(ValueError):
    """A user-correctable dataset, header, or row validation error."""


def parse_csv(dataset: str, content: bytes) -> list[dict[str, str]]:
    dataset = dataset.strip().lower()
    if dataset not in CSV_HEADERS:
        raise CsvImportError(f"Unknown dataset '{dataset}'. Choose one of: {', '.join(CSV_HEADERS)}")
    if not content:
        raise CsvImportError("The uploaded CSV is empty")
    if len(content) > MAX_CSV_BYTES:
        raise CsvImportError(f"CSV exceeds the {MAX_CSV_BYTES // (1024 * 1024)} MB upload limit")
    try:
        text_content = content.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise CsvImportError("CSV must be UTF-8 encoded (a UTF-8 BOM is allowed)") from exc

    reader = csv.DictReader(io.StringIO(text_content, newline=""))
    headers = reader.fieldnames
    expected = CSV_HEADERS[dataset]
    if not headers:
        raise CsvImportError("CSV must include a header row")
    if len(headers) != len(set(headers)):
        raise CsvImportError("CSV headers must not be duplicated")
    if set(headers) != set(expected):
        missing = sorted(set(expected) - set(headers))
        extra = sorted(set(headers) - set(expected))
        detail = []
        if missing:
            detail.append("missing: " + ", ".join(missing))
        if extra:
            detail.append("unexpected: " + ", ".join(extra))
        raise CsvImportError("CSV headers do not match the documented schema (" + "; ".join(detail) + ")")

    rows: list[dict[str, str]] = []
    for row_number, row in enumerate(reader, start=2):
        if row_number - 1 > MAX_CSV_ROWS:
            raise CsvImportError(f"CSV exceeds the {MAX_CSV_ROWS} row limit")
        if None in row:
            raise CsvImportError(f"Row {row_number}: too many columns")
        if any(value is None for value in row.values()):
            raise CsvImportError(f"Row {row_number}: too few columns")
        clean = {str(key): str(value).strip() for key, value in row.items()}
        if not any(clean.values()):
            continue
        rows.append(clean)
    return rows


def _required(row: dict[str, str], key: str, row_number: int) -> str:
    value = row.get(key, "").strip()
    if not value:
        raise CsvImportError(f"Row {row_number}: '{key}' is required")
    return value


def _optional(row: dict[str, str], key: str) -> str | None:
    value = row.get(key, "").strip()
    return value or None


def _limit(value: str | None, field: str, limit: int, row_number: int) -> str | None:
    if value is not None and len(value) > limit:
        raise CsvImportError(f"Row {row_number}: '{field}' exceeds {limit} characters")
    return value


def _date(value: str | None, field: str, row_number: int) -> str | None:
    if value is None:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise CsvImportError(f"Row {row_number}: '{field}' must use YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise CsvImportError(f"Row {row_number}: '{field}' must use YYYY-MM-DD")
    return value


def _time(value: str | None, field: str, row_number: int) -> str | None:
    if value is None:
        return None
    try:
        parsed = time_value.fromisoformat(value)
    except ValueError as exc:
        raise CsvImportError(f"Row {row_number}: '{field}' must use HH:MM") from exc
    if parsed.strftime("%H:%M") != value:
        raise CsvImportError(f"Row {row_number}: '{field}' must use HH:MM")
    return value


def _duplicate_in_database(db: Session, model: Any, values: dict[str, Any]) -> bool:
    query = db.query(model.id)
    for field, value in values.items():
        column = getattr(model, field)
        query = query.filter(column.is_(None) if value is None else column == value)
    return query.first() is not None


def _boolean(value: str, row_number: int) -> bool:
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no", ""}:
        return False
    raise CsvImportError(f"Row {row_number}: 'is_done' must be true/false, yes/no, or 1/0")


def _email(value: str, row_number: int) -> str:
    email = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@vit\.edu", email):
        raise CsvImportError(f"Row {row_number}: email must be a valid @vit.edu address")
    return email


def _new_setup_token() -> tuple[str, str, datetime]:
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return token, digest, datetime.utcnow() + timedelta(hours=24)


def ingest_rows(
    db: Session,
    dataset: str,
    rows: list[dict[str, str]],
    *,
    apply: bool,
) -> dict[str, Any]:
    """Validate and optionally stage rows. Caller owns commit/rollback."""
    dataset = dataset.strip().lower()
    if dataset not in CSV_HEADERS:
        raise CsvImportError(f"Unknown dataset '{dataset}'. Choose one of: {', '.join(CSV_HEADERS)}")
    if len(rows) > MAX_CSV_ROWS:
        raise CsvImportError(f"CSV exceeds the {MAX_CSV_ROWS} row limit")

    inserted = 0
    skipped = 0
    setup_tokens: list[dict[str, str]] = []
    seen: set[tuple[Any, ...]] = set()
    seen_users: dict[str, tuple[str, str, str | None]] = {}
    seen_prns: set[str] = set()

    for row_number, row in enumerate(rows, start=2):
        if dataset == "users":
            name = _required(row, "name", row_number)
            if len(name) > 160:
                raise CsvImportError(f"Row {row_number}: 'name' exceeds 160 characters")
            email = _email(_required(row, "email", row_number), row_number)
            role = _required(row, "role", row_number)
            if role not in {"Student", "Faculty / CR"}:
                raise CsvImportError(f"Row {row_number}: role must be Student or Faculty / CR")
            prn = _optional(row, "prn") if role == "Student" else None
            if role == "Student" and (prn is None or not re.fullmatch(r"\d{6,15}", prn)):
                raise CsvImportError(f"Row {row_number}: student PRN must contain 6–15 digits")
            key = (email,)
            user_data = (name, role, prn)
            if email in seen_users:
                if seen_users[email] != user_data:
                    raise CsvImportError(f"Row {row_number}: repeated email has conflicting user data")
                skipped += 1
                continue
            seen_users[email] = user_data
            seen.add(key)
            if prn and prn in seen_prns:
                raise CsvImportError(f"Row {row_number}: PRN already appears for another account in this file")
            if prn:
                seen_prns.add(prn)
            existing = db.query(database.User).filter(func.lower(database.User.email) == email).first()
            if existing:
                if existing.name != name or existing.role != role or existing.prn != prn:
                    raise CsvImportError(f"Row {row_number}: email already exists with different account data")
                if existing.must_reset_password and apply:
                    token, token_hash, expires_at = _new_setup_token()
                    existing.password_setup_token_hash = token_hash
                    existing.password_setup_expires_at = expires_at
                    setup_tokens.append({"email": email, "token": token})
                skipped += 1
                continue
            if prn and db.query(database.User.id).filter(database.User.prn == prn).first():
                raise CsvImportError(f"Row {row_number}: PRN already belongs to another account")
            if apply:
                token, token_hash, expires_at = _new_setup_token()
                imported = database.User(
                    name=name,
                    email=email,
                    role=role,
                    prn=prn,
                    password_hash="disabled$must-reset",
                    is_active=True,
                    must_reset_password=True,
                    password_setup_token_hash=token_hash,
                    password_setup_expires_at=expires_at,
                )
                db.add(imported)
                setup_tokens.append({"email": email, "token": token})
            inserted += 1
            continue

        if dataset == "classes":
            values = {
                "name": _limit(_required(row, "name", row_number), "name", 200, row_number),
                "day_of_week": _limit(_optional(row, "day_of_week"), "day_of_week", 20, row_number),
                "time": _time(_optional(row, "time"), "time", row_number),
                "room": _limit(_optional(row, "room"), "room", 120, row_number),
                "item_type": _optional(row, "item_type") or "Class",
                "item_date": _date(_optional(row, "item_date"), "item_date", row_number),
                "user_id": None,
            }
            if values["item_type"] not in {"Class", "Assignment", "Exam", "Event"}:
                raise CsvImportError(f"Row {row_number}: item_type is invalid")
            model = database.ClassSchedule
            duplicate_values = values
        elif dataset == "tasks":
            email = _email(_required(row, "email", row_number), row_number)
            owner = db.query(database.User).filter(func.lower(database.User.email) == email).first()
            if owner is None:
                raise CsvImportError(f"Row {row_number}: no account exists for '{email}'")
            values = {
                "name": _limit(_required(row, "name", row_number), "name", 300, row_number),
                "due_date": _date(_optional(row, "due_date"), "due_date", row_number),
                "priority": _optional(row, "priority") or "Medium",
                "task_type": _optional(row, "task_type") or "Task",
                "reminder_offset": _limit(_optional(row, "reminder_offset"), "reminder_offset", 24, row_number),
                "is_done": _boolean(row.get("is_done", ""), row_number),
                "user_id": owner.id,
            }
            if values["priority"] not in {"High", "Medium", "Low"}:
                raise CsvImportError(f"Row {row_number}: priority must be High, Medium, or Low")
            if values["task_type"] not in {"Task", "Assignment", "Exam", "Reminder", "Note"}:
                raise CsvImportError(f"Row {row_number}: task_type is invalid")
            model = database.Task
            duplicate_values = values
        elif dataset == "events":
            values = {
                "name": _limit(_required(row, "name", row_number), "name", 200, row_number),
                "club_name": _limit(_optional(row, "club_name"), "club_name", 160, row_number),
                "time": _time(_optional(row, "time"), "time", row_number),
                "event_date": _date(_optional(row, "event_date"), "event_date", row_number),
                "duration_minutes": 60,
                "room": _limit(_optional(row, "room"), "room", 120, row_number),
                "user_id": None,
            }
            raw_duration = _optional(row, "duration_minutes")
            if raw_duration:
                try:
                    values["duration_minutes"] = int(raw_duration)
                except ValueError as exc:
                    raise CsvImportError(f"Row {row_number}: duration_minutes must be an integer") from exc
            if not 1 <= values["duration_minutes"] <= 1440:
                raise CsvImportError(f"Row {row_number}: duration_minutes must be between 1 and 1440")
            model = database.Event
            duplicate_values = values
        else:  # announcements
            values = {
                "posted_by": _limit(_required(row, "posted_by", row_number), "posted_by", 200, row_number),
                "message": _limit(_required(row, "message", row_number), "message", 2000, row_number),
                "user_id": None,
            }
            model = database.Announcement
            duplicate_values = {"posted_by": values["posted_by"], "message": values["message"]}

        key = tuple(duplicate_values.values())
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        if _duplicate_in_database(db, model, duplicate_values):
            skipped += 1
            continue
        if apply:
            db.add(model(**values))
        inserted += 1

    if apply:
        db.flush()
    return {"inserted": inserted, "skipped": skipped, "setup_tokens": setup_tokens}
