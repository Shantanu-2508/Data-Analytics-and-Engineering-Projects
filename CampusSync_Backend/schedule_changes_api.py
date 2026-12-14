"""Authenticated API for dated timetable changes and campus notices."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

import database


TIME_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d$"
CHANGE_TYPES = (
    "Cancellation",
    "RoomChange",
    "TimeChange",
    "OnlineSession",
    "Holiday",
    "SpecialSchedule",
)


class ScheduleChangeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    change_type: Literal[
        "Cancellation", "RoomChange", "TimeChange", "OnlineSession", "Holiday", "SpecialSchedule"
    ]
    effective_from: date
    effective_to: Optional[date] = None
    campus: Optional[str] = Field(default=None, max_length=80)
    academic_year: Optional[str] = Field(default=None, max_length=16)
    term: Optional[str] = Field(default=None, max_length=16)
    branch: Optional[str] = Field(default=None, max_length=16)
    division: Optional[str] = Field(default=None, max_length=16)
    lab_batch: Optional[str] = Field(default=None, max_length=16)
    language_group: Optional[str] = Field(default=None, max_length=16)
    subject: Optional[str] = Field(default=None, max_length=200)
    subject_code: Optional[str] = Field(default=None, max_length=40)
    slot_type: Optional[str] = Field(default=None, max_length=40)
    old_start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    end_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    old_room: Optional[str] = Field(default=None, max_length=120)
    room: Optional[str] = Field(default=None, max_length=120)
    mode: Optional[str] = Field(default=None, max_length=80)
    source_channel: Literal["WhatsApp", "Email", "PDF", "Manual"] = "Manual"
    source_reference: Optional[str] = Field(default=None, max_length=300)
    source_published_at: Optional[date] = None


class ScheduleChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message: str
    change_type: str
    effective_from: date
    effective_to: date
    campus: Optional[str] = None
    academic_year: Optional[str] = None
    term: Optional[str] = None
    branch: Optional[str] = None
    division: Optional[str] = None
    lab_batch: Optional[str] = None
    language_group: Optional[str] = None
    subject: Optional[str] = None
    subject_code: Optional[str] = None
    slot_type: Optional[str] = None
    old_start_time: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    old_room: Optional[str] = None
    room: Optional[str] = None
    mode: Optional[str] = None
    source_channel: str
    source_reference: Optional[str] = None
    source_published_at: Optional[date] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


def _clean(value: Optional[str], *, upper: bool = False) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    return value.upper() if upper else value


def _apply_target(query, column, value: Optional[str], *, case_insensitive: bool = False):
    if value is None:
        return query.filter(column.is_(None))
    if case_insensitive:
        return query.filter(or_(column.is_(None), func.lower(column) == value.lower()))
    return query.filter(or_(column.is_(None), column == value))


def create_schedule_changes_router(
    get_db,
    get_current_user,
    admin_dependency,
    commit_or_raise,
) -> APIRouter:
    router = APIRouter(tags=["schedule-changes"])

    @router.get("/api/timetable/changes", response_model=list[ScheduleChangeResponse])
    def get_schedule_changes(
        start_date: date,
        end_date: date,
        branch: str = Query(min_length=1, max_length=16),
        division: str = Query(min_length=1, max_length=16),
        campus: Optional[str] = Query(default=None, max_length=80),
        academic_year: Optional[str] = Query(default=None, max_length=16),
        term: Optional[str] = Query(default=None, max_length=16),
        lab_batch: Optional[str] = Query(default=None, max_length=16),
        language_group: Optional[str] = Query(default=None, max_length=16),
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        if end_date < start_date:
            raise HTTPException(status_code=422, detail="end_date must be on or after start_date")
        if (end_date - start_date).days > 90:
            raise HTTPException(status_code=422, detail="Schedule-change queries are limited to 90 days")

        query = db.query(database.ScheduleChange).filter(
            database.ScheduleChange.is_active.is_(True),
            database.ScheduleChange.effective_from <= end_date,
            database.ScheduleChange.effective_to >= start_date,
        )
        dimensions = (
            ("campus", campus, True),
            ("academic_year", academic_year, False),
            ("term", term, False),
            ("branch", branch, False),
            ("division", division, False),
            ("lab_batch", lab_batch, False),
            ("language_group", language_group, False),
        )
        for name, raw_value, insensitive in dimensions:
            value = _clean(raw_value, upper=name != "campus")
            query = _apply_target(
                query,
                getattr(database.ScheduleChange, name),
                value,
                case_insensitive=insensitive,
            )
        return query.order_by(database.ScheduleChange.effective_from, database.ScheduleChange.id).limit(200).all()

    @router.get("/api/admin/schedule-changes", response_model=list[ScheduleChangeResponse])
    def list_admin_schedule_changes(
        include_inactive: bool = False,
        limit: int = Query(default=100, ge=1, le=200),
        db: Session = Depends(get_db),
        _admin=Depends(admin_dependency),
    ):
        query = db.query(database.ScheduleChange)
        if not include_inactive:
            query = query.filter(database.ScheduleChange.is_active.is_(True))
        return query.order_by(database.ScheduleChange.effective_from.desc(), database.ScheduleChange.id.desc()).limit(limit).all()

    @router.post("/api/admin/schedule-changes", response_model=ScheduleChangeResponse, status_code=201)
    def create_schedule_change(
        payload: ScheduleChangeCreate,
        db: Session = Depends(get_db),
        admin=Depends(admin_dependency),
    ):
        values = payload.model_dump()
        title = _clean(values["title"])
        message = _clean(values["message"])
        if not title or not message:
            raise HTTPException(status_code=422, detail="A title and message are required")
        end_date = values["effective_to"] or values["effective_from"]
        if end_date < values["effective_from"]:
            raise HTTPException(status_code=422, detail="effective_to must be on or after effective_from")

        change_type = values["change_type"]
        if change_type in {"Cancellation", "RoomChange", "TimeChange", "OnlineSession"} and not (
            _clean(values["subject"]) or _clean(values["subject_code"])
        ):
            raise HTTPException(status_code=422, detail="Select a subject or enter its course code for this change type")
        if change_type in {"Cancellation", "RoomChange", "TimeChange", "OnlineSession"} and not any(
            _clean(values[field]) for field in ("slot_type", "old_start_time", "old_room")
        ):
            raise HTTPException(
                status_code=422,
                detail="Select a class type, previous start time, or previous room so the change targets the correct class",
            )
        if change_type == "RoomChange" and not _clean(values["room"]):
            raise HTTPException(status_code=422, detail="Enter the new room for a room change")
        if change_type == "TimeChange":
            if not values["start_time"] or not values["end_time"]:
                raise HTTPException(status_code=422, detail="Enter the new start and end times")
            if values["end_time"] <= values["start_time"]:
                raise HTTPException(status_code=422, detail="The new end time must be later than the start time")
        if change_type == "OnlineSession" and not _clean(values["mode"]):
            raise HTTPException(status_code=422, detail="Enter the online session mode or meeting details")

        normalized = {}
        upper_fields = {"academic_year", "term", "branch", "division", "lab_batch", "language_group", "subject_code"}
        for name, value in values.items():
            if isinstance(value, str):
                normalized[name] = _clean(value, upper=name in upper_fields)
            else:
                normalized[name] = value
        normalized["title"] = title
        normalized["message"] = message
        normalized["effective_to"] = end_date
        normalized["created_by"] = admin.id
        normalized["is_active"] = True
        normalized["created_at"] = datetime.utcnow()
        normalized["updated_at"] = normalized["created_at"]

        item = database.ScheduleChange(**normalized)
        db.add(item)
        commit_or_raise(db)
        db.refresh(item)
        return item

    @router.delete("/api/admin/schedule-changes/{change_id}", status_code=204)
    def deactivate_schedule_change(
        change_id: int,
        db: Session = Depends(get_db),
        _admin=Depends(admin_dependency),
    ):
        item = db.query(database.ScheduleChange).filter(database.ScheduleChange.id == change_id).first()
        if item is None:
            raise HTTPException(status_code=404, detail="Schedule change not found")
        item.is_active = False
        item.updated_at = datetime.utcnow()
        commit_or_raise(db)

    return router
