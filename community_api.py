"""Privacy-conscious monthly pulse survey and division participation board."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

import database
import timetable_data


SURVEY_KEY = "campus-priorities"
SURVEY_QUESTION = "What should CampusSync improve first?"
RETENTION_DAYS = 90
MIN_DIVISION_RESPONSES = 20
MIN_ANSWER_RESPONSES = 5
MIN_BOARD_DIVISIONS = 2
ANSWER_LABELS = {
    "timetable": "Timetable accuracy",
    "announcements": "Announcements",
    "study_materials": "Study materials",
    "exam_info": "Exam information",
    "missing_things": "Missing Things",
    "reminders": "Class reminders",
}


class PulseSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: Literal[
        "timetable", "announcements", "study_materials", "exam_info",
        "missing_things", "reminders",
    ]
    branch: str = Field(min_length=1, max_length=16)
    division: str = Field(min_length=1, max_length=16)
    browser_token: str = Field(min_length=36, max_length=36)
    consent: bool


class PulseWithdraw(BaseModel):
    model_config = ConfigDict(extra="forbid")

    browser_token: str = Field(min_length=36, max_length=36)


class PulseSubmitResult(BaseModel):
    accepted: bool
    duplicate: bool
    period: str
    message: str


class PulseWithdrawResult(BaseModel):
    withdrawn: bool
    period: str
    message: str


class PulseAnswerSummary(BaseModel):
    answer: str
    label: str
    approximate_responses: int


class PulseDivisionSummary(BaseModel):
    branch: str
    division: str
    approximate_responses: int
    answers: list[PulseAnswerSummary]
    has_suppressed_answers: bool


class PulseBoardEntry(BaseModel):
    rank: int
    branch: str
    division: str
    approximate_responses: int


class PulseDashboard(BaseModel):
    period: str
    question: str
    minimum_division_responses: int
    minimum_answer_responses: int
    leaderboard_minimum_divisions: int
    divisions: list[PulseDivisionSummary]
    leaderboard: list[PulseBoardEntry]
    leaderboard_ready: bool
    leaderboard_note: str
    privacy_note: str


def _local_today() -> date:
    # CampusSync cohorts use the Indian academic calendar. Keep pulse periods
    # aligned to local midnight without storing an exact response timestamp.
    india_time = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(india_time).date()


def current_pulse_period() -> str:
    today = _local_today()
    return f"{today.year:04d}-{today.month:02d}"


def _browser_token_hash(token_text: str, period: str) -> str:
    try:
        token = UUID(token_text)
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(status_code=422, detail="A valid browser response token is required") from exc
    if token.version != 4:
        raise HTTPException(status_code=422, detail="A random browser response token is required")
    # Period-scoping the digest prevents linking the same browser between months.
    message = f"campussync-pulse-v1|{period}|{str(token)}".encode("utf-8")
    return hashlib.sha256(message).hexdigest()


def purge_expired_pulse_responses(db: Session) -> int:
    """Remove old response rows; callers own transaction commit/rollback."""

    cutoff = _local_today() - timedelta(days=RETENTION_DAYS)
    return (
        db.query(database.CommunityPulseResponse)
        .filter(database.CommunityPulseResponse.submitted_on < cutoff)
        .delete(synchronize_session=False)
    )


def _round_to_five(value: int) -> int:
    return ((int(value) + 2) // 5) * 5


def create_community_router(get_db, get_current_user, commit_or_raise) -> APIRouter:
    router = APIRouter(prefix="/api/community", tags=["community"])

    @router.get("/pulse", response_model=PulseDashboard)
    def get_pulse_dashboard(
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        period = current_pulse_period()
        if purge_expired_pulse_responses(db):
            commit_or_raise(db)

        rows = (
            db.query(
                database.CommunityPulseResponse.branch,
                database.CommunityPulseResponse.division,
                database.CommunityPulseResponse.answer,
                func.count(database.CommunityPulseResponse.id),
            )
            .filter(
                database.CommunityPulseResponse.survey_key == SURVEY_KEY,
                database.CommunityPulseResponse.survey_period == period,
            )
            .group_by(
                database.CommunityPulseResponse.branch,
                database.CommunityPulseResponse.division,
                database.CommunityPulseResponse.answer,
            )
            .all()
        )

        totals: dict[tuple[str, str], int] = {}
        choices: dict[tuple[str, str], dict[str, int]] = {}
        for branch, division, answer, count in rows:
            group = (branch, division)
            totals[group] = totals.get(group, 0) + count
            choices.setdefault(group, {})[answer] = count

        eligible = sorted(
            (group for group, count in totals.items() if count >= MIN_DIVISION_RESPONSES),
            key=lambda group: (-_round_to_five(totals[group]), group[0], group[1]),
        )
        divisions = []
        for branch, division in eligible:
            counts = choices[(branch, division)]
            divisions.append(
                PulseDivisionSummary(
                    branch=branch,
                    division=division,
                    approximate_responses=_round_to_five(totals[(branch, division)]),
                    answers=[
                        PulseAnswerSummary(
                            answer=answer,
                            label=label,
                            approximate_responses=_round_to_five(counts[answer]),
                        )
                        for answer, label in ANSWER_LABELS.items()
                        if counts.get(answer, 0) >= MIN_ANSWER_RESPONSES
                    ],
                    has_suppressed_answers=any(
                        0 < counts.get(answer, 0) < MIN_ANSWER_RESPONSES
                        for answer in ANSWER_LABELS
                    ),
                )
            )

        ready = len(eligible) >= MIN_BOARD_DIVISIONS
        board = []
        if ready:
            previous_score = None
            previous_rank = 0
            for index, (branch, division) in enumerate(eligible):
                score = _round_to_five(totals[(branch, division)])
                if score != previous_score:
                    previous_rank = index + 1
                    previous_score = score
                board.append(
                    PulseBoardEntry(
                        rank=previous_rank,
                        branch=branch,
                        division=division,
                        approximate_responses=score,
                    )
                )
        note = (
            "Rankings use raw opt-in monthly submissions from browser profiles, not student grades or individual activity. Counts are rounded to the nearest five; this is not a participation rate because verified division sizes are unavailable."
            if ready else
            f"The board appears after at least {MIN_BOARD_DIVISIONS} divisions each reach {MIN_DIVISION_RESPONSES} responses. No individual students are ranked."
        )
        return PulseDashboard(
            period=period,
            question=SURVEY_QUESTION,
            minimum_division_responses=MIN_DIVISION_RESPONSES,
            minimum_answer_responses=MIN_ANSWER_RESPONSES,
            leaderboard_minimum_divisions=MIN_BOARD_DIVISIONS,
            divisions=divisions,
            leaderboard=board,
            leaderboard_ready=ready,
            leaderboard_note=note,
            privacy_note=(
                "Only branch, division, a fixed-choice answer, month, a random browser-token hash, and submission date are stored. "
                "Account IDs, names, PRNs, emails, free text, and exact submission times are not stored with responses."
            ),
        )

    @router.post("/pulse/responses", response_model=PulseSubmitResult)
    def submit_pulse_response(
        payload: PulseSubmit,
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        if not payload.consent:
            raise HTTPException(status_code=422, detail="Consent is required to submit the optional pulse response")
        branch = payload.branch.strip().upper()
        division = payload.division.strip().upper()
        cohorts = timetable_data.available_cohorts(db)
        if not any(
            str(cohort.get("branch", "")).upper() == branch
            and str(cohort.get("division", "")).upper() == division
            for cohort in cohorts
        ):
            raise HTTPException(status_code=422, detail="Choose a branch and division with a published timetable")

        period = current_pulse_period()
        token_hash = _browser_token_hash(payload.browser_token, period)
        purge_expired_pulse_responses(db)
        db.add(
            database.CommunityPulseResponse(
                survey_key=SURVEY_KEY,
                survey_period=period,
                branch=branch,
                division=division,
                answer=payload.answer,
                browser_token_hash=token_hash,
                submitted_on=_local_today(),
            )
        )
        try:
            commit_or_raise(db)
        except HTTPException as exc:
            if exc.status_code != 409:
                raise
            duplicate = (
                db.query(database.CommunityPulseResponse.id)
                .filter(
                    database.CommunityPulseResponse.survey_key == SURVEY_KEY,
                    database.CommunityPulseResponse.survey_period == period,
                    database.CommunityPulseResponse.browser_token_hash == token_hash,
                )
                .first()
            )
            if not duplicate:
                raise
            return PulseSubmitResult(
                accepted=False,
                duplicate=True,
                period=period,
                message="This browser profile has already submitted this month’s pulse.",
            )
        return PulseSubmitResult(
            accepted=True,
            duplicate=False,
            period=period,
            message="Your response was recorded without your account identity.",
        )

    @router.post("/pulse/withdraw", response_model=PulseWithdrawResult)
    def withdraw_pulse_response(
        payload: PulseWithdraw,
        db: Session = Depends(get_db),
        _user=Depends(get_current_user),
    ):
        period = current_pulse_period()
        token_hash = _browser_token_hash(payload.browser_token, period)
        deleted = (
            db.query(database.CommunityPulseResponse)
            .filter(
                database.CommunityPulseResponse.survey_key == SURVEY_KEY,
                database.CommunityPulseResponse.survey_period == period,
                database.CommunityPulseResponse.browser_token_hash == token_hash,
            )
            .delete(synchronize_session=False)
        )
        purge_expired_pulse_responses(db)
        commit_or_raise(db)
        return PulseWithdrawResult(
            withdrawn=bool(deleted),
            period=period,
            message=(
                "Your current-month response was removed from the aggregate."
                if deleted else "No current-month response was found for this browser profile."
            ),
        )

    return router
