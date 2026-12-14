"""Authenticated timetable API routes.

The router factories receive the application's auth/session dependencies so
this module does not import ``main`` and create a cycle.
"""

from __future__ import annotations

import hashlib
import io
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import timetable_data
from parse_timetable import TimetableParseError, parse_timetable_pdf
from timetable_data import TimetableImportError


MAX_TIMETABLE_BYTES = 20 * 1024 * 1024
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


def create_timetable_router(get_db, get_current_user) -> APIRouter:
    router = APIRouter(prefix="/api/timetable", tags=["timetable"])

    @router.get("/groups", response_model=list[TimetableGroupResponse])
    def get_timetable_groups(
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        return timetable_data.available_cohorts(db)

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

    @router.post("/api/admin/timetable/import")
    async def upload_timetable(
        file: UploadFile = File(...),
        replace: bool = False,
        db: Session = Depends(get_db),
        _admin=Depends(admin_dependency),
    ):
        try:
            content = await file.read(MAX_TIMETABLE_BYTES + 1)
            if len(content) > MAX_TIMETABLE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=(
                        "Timetable PDF exceeds the "
                        f"{MAX_TIMETABLE_BYTES // (1024 * 1024)} MB limit"
                    ),
                )
            if not content:
                raise HTTPException(status_code=422, detail="The uploaded timetable is empty")

            records = parse_timetable_pdf(io.BytesIO(content))
            source_name = Path(file.filename or "timetable.pdf").name
            result = timetable_data.upsert_timetable(
                db,
                records,
                source_file=source_name,
                source_hash=hashlib.sha256(content).hexdigest(),
                apply=True,
                replace=replace,
            )
            commit_or_raise(db)
            return {
                "dataset": "timetable",
                "source_file": source_name,
                "replace": replace,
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

    return router
