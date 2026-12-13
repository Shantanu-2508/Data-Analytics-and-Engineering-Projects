"""Authenticated timetable API routes.

The router factories receive the application's auth/session dependencies so
this module does not import ``main`` and create a cycle.
"""

from __future__ import annotations

import hashlib
import io
import secrets
from datetime import datetime, time as time_value, timedelta
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import timetable_data
import database
from parse_timetable import TimetableParseError, parse_timetable_pdf
from timetable_data import TimetableImportError


MAX_TIMETABLE_BYTES = 20 * 1024 * 1024
IMPORT_PREVIEW_TTL = timedelta(minutes=20)
DAY_NAMES = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


class TimetableEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    academic_year: str
    term: str
    campus: Optional[str] = None
    branch: str
    division: str
    lab_batch: Optional[str] = None
    language_group: Optional[str] = None
    day_of_week: str
    start_time: str
    end_time: Optional[str] = None
    subject: str
    subject_code: Optional[str] = None
    faculty: Optional[str] = None
    room: Optional[str] = None
    slot_type: str
    source_file: Optional[str] = None
    source_hash: Optional[str] = None
    imported_at: Optional[datetime] = None


class TimetableGroupResponse(BaseModel):
    academic_year: str
    term: str
    campus: Optional[str] = None
    branch: str
    division: str
    lab_batch: Optional[str] = None
    language_group: Optional[str] = None
    classes: int


class TeacherLookupResponse(BaseModel):
    """A teacher's schedule within one explicitly selected cohort feed."""

    faculty: str
    matched_subjects: list[str]
    current_periods: list[TimetableEntryResponse]
    upcoming_periods: list[TimetableEntryResponse]
    current_status_unknown: bool = False
    latest_imported_at: Optional[datetime] = None
    is_stale: bool = False


def create_timetable_router(get_db, get_current_user) -> APIRouter:
    router = APIRouter(prefix="/api/timetable", tags=["timetable"])

    @router.get("/groups", response_model=list[TimetableGroupResponse])
    def get_timetable_groups(
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        return timetable_data.available_cohorts(db)

    @router.get("/teachers/lookup", response_model=list[TeacherLookupResponse])
    def lookup_teachers(
        q: str = Query(min_length=2, max_length=80),
        branch: str = Query(min_length=1, max_length=16),
        division: str = Query(min_length=1, max_length=16),
        day_of_week: str = Query(min_length=3, max_length=20),
        current_time: str = Query(min_length=5, max_length=5),
        academic_year: Optional[str] = Query(default=None, max_length=16),
        term: Optional[str] = Query(default=None, max_length=16),
        campus: Optional[str] = Query(default=None, max_length=32),
        lab_batch: Optional[str] = Query(default=None, max_length=8),
        language_group: Optional[str] = Query(default=None, max_length=16),
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        """Find matching faculty and show periods from the selected cohort only."""
        day = day_of_week.strip().capitalize()
        if day not in DAY_NAMES:
            raise HTTPException(status_code=422, detail="day_of_week is not a valid weekday")
        try:
            now_time = time_value.fromisoformat(current_time)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="current_time must use HH:MM") from exc
        if now_time.strftime("%H:%M") != current_time:
            raise HTTPException(status_code=422, detail="current_time must use HH:MM")

        cohort_query = db.query(timetable_data.TimetableEntry).filter(
            timetable_data.TimetableEntry.branch == branch.strip().upper(),
            timetable_data.TimetableEntry.division == division.strip().upper(),
        )
        optional_filters = (
            ("academic_year", academic_year),
            ("term", term),
            ("campus", campus),
        )
        for field, value in optional_filters:
            if value:
                cohort_query = cohort_query.filter(
                    getattr(timetable_data.TimetableEntry, field) == value.strip()
                )
        if lab_batch:
            cohort_query = cohort_query.filter(
                timetable_data.TimetableEntry.lab_batch.is_(None)
                | (timetable_data.TimetableEntry.lab_batch == lab_batch.strip().upper())
            )
        if language_group:
            cohort_query = cohort_query.filter(
                timetable_data.TimetableEntry.language_group.is_(None)
                | (timetable_data.TimetableEntry.language_group == language_group.strip().upper())
            )

        rows = cohort_query.all()
        term_lower = q.strip().casefold()

        def has_match(value: Optional[str]) -> bool:
            return bool(value and term_lower in value.casefold())

        matched_rows = [
            row
            for row in rows
            if has_match(row.faculty) or has_match(row.subject) or has_match(row.subject_code)
        ]
        if not matched_rows:
            return []

        faculty_names: dict[str, str] = {}
        unlisted_subjects: dict[str, list[timetable_data.TimetableEntry]] = {}
        for row in matched_rows:
            faculty = (row.faculty or "").strip()
            if faculty and faculty.casefold() not in {"tba", "to be announced", "n/a", "unknown"}:
                faculty_names.setdefault(faculty.casefold(), faculty)
            else:
                subject_key = (row.subject_code or row.subject).strip().casefold()
                unlisted_subjects.setdefault(subject_key, []).append(row)

        today_index = DAY_NAMES.index(day)

        def period_order(row: timetable_data.TimetableEntry) -> tuple[int, str, str]:
            row_day = row.day_of_week.strip().capitalize()
            day_index = DAY_NAMES.index(row_day) if row_day in DAY_NAMES else today_index
            return ((day_index - today_index) % len(DAY_NAMES), row.start_time or "", row.subject or "")

        def periods_for(schedule: list[timetable_data.TimetableEntry]):
            ordered = sorted(schedule, key=period_order)
            current = []
            upcoming = []
            current_unknown = False
            for row in ordered:
                if row.day_of_week.strip().capitalize() != day:
                    continue
                if not row.end_time:
                    if row.start_time <= current_time:
                        current_unknown = True
                    continue
                if row.start_time <= current_time < row.end_time:
                    current.append(row)
            for row in ordered:
                row_day = row.day_of_week.strip().capitalize()
                if row_day == day and row.start_time <= current_time:
                    continue
                upcoming.append(row)
                if len(upcoming) == 4:
                    break
            return current, current_unknown, upcoming

        now = datetime.utcnow()
        stale_before = now - timedelta(days=60)
        imports = [row.imported_at for row in rows if row.imported_at is not None]
        latest_imported_at = max(imports) if imports else None
        is_stale = bool(latest_imported_at and latest_imported_at < stale_before)
        results = []

        def add_result(faculty_label: str, schedule, matched_subject_rows):
            current, current_unknown, upcoming = periods_for(schedule)
            results.append({
                "faculty": faculty_label,
                "matched_subjects": sorted({row.subject for row in matched_subject_rows if row.subject}),
                "current_periods": current,
                "current_status_unknown": current_unknown and not current,
                "upcoming_periods": upcoming,
                "latest_imported_at": latest_imported_at,
                "is_stale": is_stale,
            })

        for key, faculty in sorted(faculty_names.items(), key=lambda item: item[1].casefold()):
            schedule = [row for row in rows if (row.faculty or "").strip().casefold() == key]
            teacher_matches = [
                row for row in matched_rows
                if (row.faculty or "").strip().casefold() == key
            ]
            add_result(faculty, schedule, teacher_matches)

        for key, subject_rows in sorted(unlisted_subjects.items()):
            subject_label = subject_rows[0].subject or "Matching subject"
            add_result(
                "Faculty not listed · " + subject_label,
                subject_rows,
                subject_rows,
            )

        return results[:30]

    @router.get("/teachers", response_model=list[TimetableEntryResponse])
    def search_timetable_teachers(
        q: str = Query(min_length=2, max_length=80),
        limit: int = Query(default=30, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=10_000),
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        """Search timetable rows by faculty name, subject, or subject code."""
        term = q.strip()
        if len(term) < 2:
            raise HTTPException(status_code=422, detail="Search requires at least two characters")
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        return (
            db.query(timetable_data.TimetableEntry)
            .filter(
                or_(
                    timetable_data.TimetableEntry.faculty.ilike(pattern, escape="\\"),
                    timetable_data.TimetableEntry.subject.ilike(pattern, escape="\\"),
                    timetable_data.TimetableEntry.subject_code.ilike(pattern, escape="\\"),
                )
            )
            .order_by(
                timetable_data.TimetableEntry.faculty,
                timetable_data.TimetableEntry.subject,
                timetable_data.TimetableEntry.day_of_week,
                timetable_data.TimetableEntry.start_time,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )

    @router.get("", response_model=list[TimetableEntryResponse])
    def get_timetable(
        branch: str = Query(min_length=1, max_length=16),
        division: str = Query(min_length=1, max_length=16),
        academic_year: Optional[str] = Query(default=None, max_length=16),
        term: Optional[str] = Query(default=None, max_length=16),
        campus: Optional[str] = Query(default=None, max_length=32),
        lab_batch: Optional[str] = Query(default=None, max_length=8),
        language_group: Optional[str] = Query(default=None, max_length=16),
        day_of_week: Optional[str] = Query(default=None, max_length=20),
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        if day_of_week and day_of_week.strip().capitalize() not in DAY_NAMES:
            raise HTTPException(status_code=422, detail="day_of_week is not a valid weekday")
        try:
            return timetable_data.query_timetable(
                db,
                branch=branch,
                division=division,
                academic_year=academic_year,
                term=term,
                campus=campus,
                lab_batch=lab_batch,
                language_group=language_group,
                day_of_week=day_of_week,
            )
        except TimetableImportError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router


def create_timetable_admin_router(
    get_db,
    admin_dependency,
    commit_or_raise,
) -> APIRouter:
    router = APIRouter(tags=["timetable-admin"])

    async def read_timetable_pdf(file: UploadFile) -> tuple[bytes, str, str]:
        raw_name = (file.filename or "").replace("\\", "/")
        source_name = Path(raw_name).name
        if not source_name or len(source_name) > 240 or Path(source_name).suffix.lower() != ".pdf":
            raise HTTPException(status_code=415, detail="Upload a timetable PDF with a .pdf filename")
        content = await file.read(MAX_TIMETABLE_BYTES + 1)
        if len(content) > MAX_TIMETABLE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Timetable PDF exceeds the {MAX_TIMETABLE_BYTES // (1024 * 1024)} MB limit",
            )
        if not content:
            raise HTTPException(status_code=422, detail="The uploaded timetable is empty")
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="The uploaded file does not have a PDF signature")
        return content, source_name, hashlib.sha256(content).hexdigest()

    def parse_and_preview(db: Session, content: bytes, source_name: str, source_hash: str, replace: bool):
        records = parse_timetable_pdf(io.BytesIO(content))
        summary = timetable_data.upsert_timetable(
            db,
            records,
            source_file=source_name,
            source_hash=source_hash,
            apply=False,
            replace=False,
        )
        replace_count = 0
        if replace:
            for group in summary["groups"]:
                replace_count += db.query(timetable_data.TimetableEntry).filter(
                    timetable_data.TimetableEntry.academic_year == group["academic_year"],
                    timetable_data.TimetableEntry.term == group["term"],
                    timetable_data.TimetableEntry.branch == group["branch"],
                    timetable_data.TimetableEntry.division == group["division"],
                ).count()
        sample_fields = (
            "day_of_week", "start_time", "end_time", "subject", "subject_code",
            "faculty", "room", "slot_type", "lab_batch", "language_group",
        )
        sample = [{field: row.get(field) for field in sample_fields} for row in records[:20]]
        return {
            **summary,
            "replace_existing": replace,
            "would_replace": replace_count,
            "sample_rows": sample,
        }

    @router.post("/api/admin/timetable/import/preview")
    async def preview_timetable_import(
        file: UploadFile = File(...),
        replace: bool = False,
        db: Session = Depends(get_db),
        admin=Depends(admin_dependency),
    ):
        try:
            content, source_name, source_hash = await read_timetable_pdf(file)
            preview_data = parse_and_preview(db, content, source_name, source_hash, replace)
            token = secrets.token_urlsafe(32)
            now = datetime.utcnow()
            preview = database.TimetableImportPreview(
                token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
                source_file=source_name,
                source_hash=source_hash,
                replace_existing=replace,
                preview_data=preview_data,
                created_by=admin.id,
                created_at=now,
                expires_at=now + IMPORT_PREVIEW_TTL,
            )
            db.add(preview)
            db.query(database.TimetableImportPreview).filter(
                database.TimetableImportPreview.expires_at <= now
            ).delete(synchronize_session=False)
            commit_or_raise(db)
            return {
                "preview_id": token,
                "source_file": source_name,
                "source_hash": source_hash,
                "expires_at": preview.expires_at,
                **preview_data,
            }
        except HTTPException:
            db.rollback()
            raise
        except (TimetableParseError, TimetableImportError) as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SQLAlchemyError as exc:
            db.rollback()
            raise HTTPException(status_code=500, detail="Timetable preview failed") from exc
        finally:
            await file.close()

    @router.post("/api/admin/timetable/import")
    async def apply_timetable_import(
        file: UploadFile = File(...),
        preview_id: Optional[str] = Query(default=None, min_length=30, max_length=100),
        db: Session = Depends(get_db),
        admin=Depends(admin_dependency),
    ):
        try:
            if not preview_id:
                raise HTTPException(
                    status_code=428,
                    detail="Preview this PDF first, then submit the returned preview_id to publish it",
                )
            token_hash = hashlib.sha256(preview_id.encode("utf-8")).hexdigest()
            preview = db.query(database.TimetableImportPreview).filter(
                database.TimetableImportPreview.token_hash == token_hash,
                database.TimetableImportPreview.created_by == admin.id,
            ).first()
            if preview is None:
                raise HTTPException(status_code=409, detail="Import preview is missing or has already been used")
            if preview.expires_at <= datetime.utcnow():
                db.delete(preview)
                commit_or_raise(db)
                raise HTTPException(status_code=410, detail="Import preview expired; review the PDF again")
            content, source_name, source_hash = await read_timetable_pdf(file)
            if source_name != preview.source_file or source_hash != preview.source_hash:
                raise HTTPException(status_code=409, detail="The PDF differs from the reviewed preview")
            records = parse_timetable_pdf(io.BytesIO(content))
            result = timetable_data.upsert_timetable(
                db,
                records,
                source_file=source_name,
                source_hash=source_hash,
                apply=True,
                replace=preview.replace_existing,
            )
            groups = preview.preview_data.get("groups", [])
            replace_existing = preview.replace_existing
            replaced_count = preview.preview_data.get("would_replace", 0)
            single_group = groups[0] if len(groups) == 1 else {}
            audit = database.TimetableImportAudit(
                source_file=source_name,
                source_hash=source_hash,
                academic_year=single_group.get("academic_year"),
                term=single_group.get("term"),
                row_count=result["total"],
                inserted_count=result["inserted"],
                updated_count=result["updated"],
                skipped_count=result["skipped"],
                replaced_count=replaced_count,
                cohorts_json=groups,
                replace_existing=replace_existing,
                imported_by=admin.id,
                imported_at=datetime.utcnow(),
            )
            db.add(audit)
            db.delete(preview)
            commit_or_raise(db)
            return {
                "dataset": "timetable",
                "source_file": source_name,
                "replace": replace_existing,
                "import_id": audit.id,
                "replaced": replaced_count,
                **result,
            }
        except HTTPException:
            db.rollback()
            raise
        except (TimetableParseError, TimetableImportError) as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SQLAlchemyError as exc:
            db.rollback()
            raise HTTPException(status_code=500, detail="Timetable import failed") from exc
        finally:
            await file.close()

    @router.get("/api/admin/timetable/imports")
    def list_timetable_imports(
        limit: int = Query(default=20, ge=1, le=100),
        db: Session = Depends(get_db),
        _admin=Depends(admin_dependency),
    ):
        rows = db.query(database.TimetableImportAudit).order_by(
            database.TimetableImportAudit.imported_at.desc(),
            database.TimetableImportAudit.id.desc(),
        ).limit(limit).all()
        return [
            {
                "id": row.id,
                "source_file": row.source_file,
                "source_hash": row.source_hash,
                "academic_year": row.academic_year,
                "term": row.term,
                "row_count": row.row_count,
                "inserted_count": row.inserted_count,
                "updated_count": row.updated_count,
                "skipped_count": row.skipped_count,
                "replaced_count": row.replaced_count,
                "groups": row.cohorts_json,
                "replace_existing": row.replace_existing,
                "imported_at": row.imported_at,
            }
            for row in rows
        ]

    return router
