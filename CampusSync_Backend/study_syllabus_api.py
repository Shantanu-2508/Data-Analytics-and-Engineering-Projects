"""Authenticated read and admin publish routes for structured course syllabi."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

import database


class SyllabusSection(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    items: list[str] = Field(default_factory=list, max_length=400)


class SyllabusCourse(BaseModel):
    course_code: str = Field(min_length=4, max_length=24, pattern=r"^ES[0-9]{5}[A-D]?$")
    course_name: str = Field(min_length=1, max_length=200)
    semester: int = Field(ge=1, le=2)
    module: Literal["Module 1", "Module 2", "Semester common"]
    credits: int = Field(ge=0, le=40)
    lecture_hours_per_week: int = Field(ge=0, le=20)
    tutorial_hours_per_week: int = Field(ge=0, le=20)
    practical_hours_per_week: int = Field(ge=0, le=30)
    total_hours_per_week: int = Field(ge=0, le=60)
    choice_group: Optional[str] = Field(default=None, max_length=80)
    details_available: bool
    source_pages: list[int] = Field(default_factory=list, max_length=80)
    source_title: Optional[str] = Field(default=None, max_length=200)
    structure_note: Optional[str] = Field(default=None, max_length=500)
    sections: list[SyllabusSection] = Field(default_factory=list, max_length=40)


class ProgramOutcome(BaseModel):
    code: str = Field(min_length=2, max_length=12)
    description: str = Field(min_length=1, max_length=2000)


class StudySyllabusPayload(BaseModel):
    academic_year: str = Field(min_length=4, max_length=24, pattern=r"^[0-9]{4}-[0-9]{2}$")
    program: str = Field(min_length=1, max_length=120)
    department: str = Field(min_length=1, max_length=200)
    institute: str = Field(min_length=1, max_length=200)
    pattern: Optional[str] = Field(default=None, max_length=40)
    document_title: str = Field(min_length=1, max_length=240)
    source_file: str = Field(min_length=1, max_length=240)
    source_revision: Optional[str] = Field(default=None, max_length=60)
    issue: Optional[str] = Field(default=None, max_length=160)
    source_page_count: int = Field(ge=1, le=2000)
    course_count: int = Field(ge=1, le=200)
    detailed_course_count: int = Field(ge=0, le=200)
    program_outcomes: list[ProgramOutcome] = Field(default_factory=list, max_length=40)
    notes: list[str] = Field(default_factory=list, max_length=40)
    source_pages: dict[str, list[int]] = Field(default_factory=dict)
    courses: list[SyllabusCourse] = Field(min_length=1, max_length=200)


class StudySyllabusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    academic_year: str
    program: str
    department: str
    institute: str
    pattern: Optional[str] = None
    document_title: str
    source_file: str
    source_revision: Optional[str] = None
    issue: Optional[str] = None
    source_page_count: int
    course_count: int
    detailed_course_count: int
    program_outcomes: list[ProgramOutcome]
    notes: list[str]
    source_pages: dict[str, list[int]]
    courses: list[SyllabusCourse]
    created_at: datetime
    updated_at: datetime


def create_study_syllabus_router(
    get_db,
    get_current_user,
    admin_dependency,
    commit_or_raise,
) -> APIRouter:
    router = APIRouter(tags=["study-materials"])

    @router.get(
        "/api/study-syllabi/{academic_year}",
        response_model=StudySyllabusResponse,
    )
    def get_study_syllabus(
        academic_year: str,
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        syllabus = (
            db.query(database.StudySyllabus)
            .filter(database.StudySyllabus.academic_year == academic_year)
            .first()
        )
        if syllabus is None:
            raise HTTPException(status_code=404, detail="Syllabus catalog not found")
        return syllabus

    @router.put(
        "/api/admin/study-syllabi/{academic_year}",
        response_model=StudySyllabusResponse,
    )
    def upsert_study_syllabus(
        academic_year: str,
        payload: StudySyllabusPayload,
        db: Session = Depends(get_db),
        _admin=Depends(admin_dependency),
    ):
        if payload.academic_year != academic_year:
            raise HTTPException(status_code=422, detail="Academic year must match the URL")

        codes = [course.course_code for course in payload.courses]
        if len(codes) != len(set(codes)):
            raise HTTPException(status_code=422, detail="Course codes must be unique")
        if payload.course_count != len(payload.courses):
            raise HTTPException(status_code=422, detail="course_count must match the courses list")
        detailed_count = sum(course.details_available for course in payload.courses)
        if payload.detailed_course_count != detailed_count:
            raise HTTPException(
                status_code=422,
                detail="detailed_course_count must match the courses list",
            )

        values: dict[str, Any] = payload.model_dump()
        values["courses"] = [course.model_dump() for course in payload.courses]
        values["program_outcomes"] = [
            outcome.model_dump() for outcome in payload.program_outcomes
        ]
        syllabus = (
            db.query(database.StudySyllabus)
            .filter(database.StudySyllabus.academic_year == academic_year)
            .first()
        )
        if syllabus is None:
            syllabus = database.StudySyllabus(**values)
            db.add(syllabus)
        else:
            for key, value in values.items():
                setattr(syllabus, key, value)
        commit_or_raise(db)
        db.refresh(syllabus)
        return syllabus

    return router
