"""CampusSync API.

Set CAMPUSSYNC_TOKEN_SECRET to a random value of at least 32 bytes before
using login. Set CAMPUSSYNC_ADMIN_EMAIL and CAMPUSSYNC_ADMIN_PASSWORD together
to create the initial administrator on application startup.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
from datetime import date, datetime, time as time_value
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import (
    Depends,
    File,
    FastAPI,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

import database
from community_api import create_community_router, purge_expired_pulse_responses
from campussync_csv import CsvImportError, MAX_CSV_BYTES, ingest_rows, parse_csv
from timetable_api import create_timetable_admin_router, create_timetable_router
from schedule_changes_api import create_schedule_changes_router
from study_syllabus_api import create_study_syllabus_router
from campus_materials_api import create_materials_router


logger = logging.getLogger("campussync.api")
app = FastAPI(title="CampusSync API", version="3.1.0")

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CAMPUSSYNC_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

bearer_scheme = HTTPBearer(auto_error=False)
TOKEN_TTL_SECONDS = 30 * 24 * 60 * 60
FRONTEND_FILE = Path(__file__).with_name("CampusSync_.html")
BRIDGE_FILE = Path(__file__).with_name("api.js")
APP_SHELL_CSS_FILE = Path(__file__).with_name("app-shell.css")
APP_SHELL_JS_FILE = Path(__file__).with_name("app-shell.js")
MISSING_THINGS_IMAGE_DIR = Path(__file__).with_name("data") / "missing-things"


def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _token_secret() -> bytes:
    secret = os.getenv("CAMPUSSYNC_TOKEN_SECRET", "").encode("utf-8")
    if len(secret) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured. Set CAMPUSSYNC_TOKEN_SECRET.",
        )
    return secret


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64url(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_access_token(user_id: int) -> str:
    payload = _b64url(
        json.dumps(
            {"sub": user_id, "exp": int(time.time()) + TOKEN_TTL_SECONDS},
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    )
    signature = hmac.new(_token_secret(), payload.encode("ascii"), hashlib.sha256).digest()
    return f"{payload}.{_b64url(signature)}"


def read_access_token(token: str) -> int:
    try:
        payload_text, signature_text = token.split(".", 1)
        expected = hmac.new(
            _token_secret(), payload_text.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(expected, _unb64url(signature_text)):
            raise ValueError("invalid signature")
        payload = json.loads(_unb64url(payload_text))
        if int(payload["exp"]) <= int(time.time()):
            raise ValueError("expired token")
        user_id = int(payload["sub"])
        if user_id <= 0:
            raise ValueError("invalid subject")
        return user_id
    except HTTPException:
        raise
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def commit_or_raise(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The record conflicts with existing data") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database operation failed")
        raise HTTPException(status_code=500, detail="Database operation failed") from exc


def normalized_email(email: str) -> str:
    result = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@vit\.edu", result):
        raise HTTPException(status_code=422, detail="Use a valid @vit.edu email address")
    return result


def normalized_date(value: Optional[str]) -> Optional[str]:
    if value is None or not value.strip():
        return None
    value = value.strip()
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Dates must use YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise HTTPException(status_code=422, detail="Dates must use YYYY-MM-DD")
    return value


def validate_time(value: Optional[str]) -> Optional[str]:
    if value is None or not value.strip():
        return None
    value = value.strip()
    try:
        parsed = time_value.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Times must use HH:MM") from exc
    if parsed.strftime("%H:%M") != value:
        raise HTTPException(status_code=422, detail="Times must use HH:MM")
    return value


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["Student", "Faculty / CR"]
    prn: Optional[str] = Field(default=None, max_length=32)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class AccountSetup(BaseModel):
    setup_token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=8, max_length=256)


class UserResponse(ORMModel):
    id: int
    name: str
    email: str
    role: str
    prn: Optional[str] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    due_date: Optional[str] = None
    priority: Literal["High", "Medium", "Low"] = "Medium"
    task_type: Literal["Task", "Assignment", "Exam", "Reminder", "Note"] = "Task"
    reminder_offset: Optional[str] = Field(default=None, max_length=24)


class TaskUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=300)
    due_date: Optional[str] = None
    priority: Optional[Literal["High", "Medium", "Low"]] = None
    is_done: Optional[bool] = None
    task_type: Optional[Literal["Task", "Assignment", "Exam", "Reminder", "Note"]] = None
    reminder_offset: Optional[str] = Field(default=None, max_length=24)


class TaskResponse(ORMModel):
    id: int
    name: str
    due_date: Optional[str] = None
    priority: str
    is_done: bool
    task_type: str
    reminder_offset: Optional[str] = None


class TaskSummary(BaseModel):
    total: int
    done: int
    pending: int


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    day_of_week: Optional[str] = Field(default=None, max_length=20)
    time: Optional[str] = None
    room: Optional[str] = Field(default=None, max_length=120)
    item_type: Literal["Class", "Assignment", "Exam", "Event"] = "Class"
    item_date: Optional[str] = None


class ClassResponse(ORMModel):
    id: int
    name: str
    day_of_week: Optional[str] = None
    time: Optional[str] = None
    room: Optional[str] = None
    item_type: str
    item_date: Optional[str] = None
    user_id: Optional[int] = None


class EventCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    club_name: Optional[str] = Field(default=None, max_length=160)
    time: Optional[str] = None
    event_date: Optional[str] = None
    duration_minutes: int = Field(default=60, ge=1, le=1440)
    room: Optional[str] = Field(default=None, max_length=120)


class EventResponse(ORMModel):
    id: int
    name: str
    club_name: Optional[str] = None
    time: Optional[str] = None
    event_date: Optional[str] = None
    duration_minutes: int
    room: Optional[str] = None
    user_id: Optional[int] = None


class AnnouncementSection(BaseModel):
    heading: str = Field(min_length=1, max_length=100)
    intro: Optional[str] = Field(default=None, max_length=600)
    bullets: List[str] = Field(default_factory=list, max_length=16)


class AnnouncementCreate(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    title: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = Field(default=None, max_length=64)
    organizer: Optional[str] = Field(default=None, max_length=160)
    audience: Optional[str] = Field(default=None, max_length=160)
    source_channel: Literal["WhatsApp", "Email", "PDF", "Manual"] = "Manual"
    source_reference: Optional[str] = Field(default=None, max_length=300)
    source_published_at: Optional[date] = None
    event_label: Optional[str] = Field(default=None, max_length=160)
    event_start_at: Optional[AwareDatetime] = None
    event_end_at: Optional[AwareDatetime] = None
    event_mode: Optional[str] = Field(default=None, max_length=60)
    registration_url: Optional[AnyHttpUrl] = None
    contact_info: Optional[str] = Field(default=None, max_length=300)
    details: List[AnnouncementSection] = Field(default_factory=list, max_length=12)


class AnnouncementResponse(ORMModel):
    id: int
    posted_by: str
    message: str
    title: Optional[str] = None
    category: Optional[str] = None
    organizer: Optional[str] = None
    audience: Optional[str] = None
    source_channel: Optional[str] = None
    source_reference: Optional[str] = None
    source_published_at: Optional[date] = None
    event_label: Optional[str] = None
    event_start_at: Optional[AwareDatetime] = None
    event_end_at: Optional[AwareDatetime] = None
    event_mode: Optional[str] = None
    registration_url: Optional[AnyHttpUrl] = None
    contact_info: Optional[str] = None
    details: Optional[List[AnnouncementSection]] = None
    created_at: Optional[datetime] = None
    user_id: Optional[int] = None


class MissingThingCreate(BaseModel):
    item_type: Literal["Lost", "Found"]
    item_name: str = Field(min_length=1, max_length=160)
    category: Optional[str] = Field(default=None, max_length=60)
    description: str = Field(min_length=1, max_length=1000)
    location: str = Field(min_length=1, max_length=180)
    item_date: Optional[date] = None
    time_note: Optional[str] = Field(default=None, max_length=80)
    contact_instructions: Optional[str] = Field(default=None, max_length=240)
    source_channel: Literal["WhatsApp", "Email", "PDF", "Manual"] = "Manual"
    source_reference: Optional[str] = Field(default=None, max_length=300)


class MissingThingStatusUpdate(BaseModel):
    status: Literal["Open", "Resolved"]


class MissingThingResponse(ORMModel):
    id: int
    item_type: str
    item_name: str
    category: Optional[str] = None
    description: str
    location: str
    item_date: Optional[date] = None
    time_note: Optional[str] = None
    contact_instructions: Optional[str] = None
    source_channel: Optional[str] = None
    source_reference: Optional[str] = None
    image_url: Optional[str] = None
    status: str
    reported_by: str
    created_at: datetime
    can_manage: bool = False


class ExamScheduleUpsert(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    exam_type: Literal["Mid-semester", "End-semester", "Quiz", "Practical", "Viva", "Other"] = "Other"
    course_code: Optional[str] = Field(default=None, max_length=40)
    course_name: Optional[str] = Field(default=None, max_length=200)
    exam_date: date
    start_time: Optional[str] = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    end_time: Optional[str] = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    venue: Optional[str] = Field(default=None, max_length=180)
    instructions: Optional[str] = Field(default=None, max_length=1200)
    status: Literal["Scheduled", "Rescheduled", "Cancelled"] = "Scheduled"
    campus: Optional[str] = Field(default=None, max_length=80)
    branch: Optional[str] = Field(default=None, max_length=80)
    division: Optional[str] = Field(default=None, max_length=40)
    lab_batch: Optional[str] = Field(default=None, max_length=40)
    language_group: Optional[str] = Field(default=None, max_length=40)
    academic_year: Optional[str] = Field(default=None, max_length=24)
    term: Optional[str] = Field(default=None, max_length=24)
    source_key: str = Field(min_length=1, max_length=300)
    source_channel: Literal["WhatsApp", "Email", "PDF", "Manual"] = "Manual"
    source_reference: Optional[str] = Field(default=None, max_length=300)
    source_url: Optional[AnyHttpUrl] = None
    source_published_at: Optional[date] = None


class ExamScheduleResponse(ORMModel):
    id: int
    title: str
    exam_type: str
    course_code: Optional[str] = None
    course_name: Optional[str] = None
    exam_date: date
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    instructions: Optional[str] = None
    status: str
    campus: Optional[str] = None
    branch: Optional[str] = None
    division: Optional[str] = None
    lab_batch: Optional[str] = None
    language_group: Optional[str] = None
    academic_year: Optional[str] = None
    term: Optional[str] = None
    source_key: str
    source_channel: str
    source_reference: Optional[str] = None
    source_url: Optional[AnyHttpUrl] = None
    source_published_at: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class ExamProgramModule(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    duration_min: Optional[int] = Field(default=None, ge=0, le=600)
    duration_max: Optional[int] = Field(default=None, ge=0, le=600)
    topics: List[str] = Field(default_factory=list, max_length=40)


class ExamProgramSource(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    file_name: str = Field(min_length=1, max_length=240)
    pages: Optional[str] = Field(default=None, max_length=80)
    note: Optional[str] = Field(default=None, max_length=300)


class ExamProgramUpsert(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    date_start: Optional[date] = None
    date_end: Optional[date] = None
    format_label: Optional[str] = Field(default=None, max_length=100)
    venue_note: Optional[str] = Field(default=None, max_length=500)
    slot_note: Optional[str] = Field(default=None, max_length=500)
    eligibility_note: Optional[str] = Field(default=None, max_length=500)
    duration_min: Optional[int] = Field(default=None, ge=0, le=600)
    duration_max: Optional[int] = Field(default=None, ge=0, le=600)
    total_marks: Optional[int] = Field(default=None, ge=0, le=1000)
    scoring_note: Optional[str] = Field(default=None, max_length=800)
    proctoring_note: Optional[str] = Field(default=None, max_length=500)
    modules: List[ExamProgramModule] = Field(default_factory=list, max_length=20)
    requirements: List[str] = Field(default_factory=list, max_length=30)
    test_rules: List[str] = Field(default_factory=list, max_length=40)
    start_steps: List[str] = Field(default_factory=list, max_length=20)
    prep_resources: List[str] = Field(default_factory=list, max_length=20)
    clarifications: List[str] = Field(default_factory=list, max_length=20)
    sources: List[ExamProgramSource] = Field(default_factory=list, max_length=20)
    status: Literal["Scheduled", "Completed", "Cancelled"] = "Scheduled"


class ExamProgramResponse(ORMModel):
    id: int
    program_key: str
    title: str
    date_start: Optional[date] = None
    date_end: Optional[date] = None
    format_label: Optional[str] = None
    venue_note: Optional[str] = None
    slot_note: Optional[str] = None
    eligibility_note: Optional[str] = None
    duration_min: Optional[int] = None
    duration_max: Optional[int] = None
    total_marks: Optional[int] = None
    scoring_note: Optional[str] = None
    proctoring_note: Optional[str] = None
    modules: List[ExamProgramModule] = Field(default_factory=list)
    requirements: List[str] = Field(default_factory=list)
    test_rules: List[str] = Field(default_factory=list)
    start_steps: List[str] = Field(default_factory=list)
    prep_resources: List[str] = Field(default_factory=list)
    clarifications: List[str] = Field(default_factory=list)
    sources: List[ExamProgramSource] = Field(default_factory=list)
    status: str
    created_at: datetime
    updated_at: datetime


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> database.User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = read_access_token(credentials.credentials)
    user = db.query(database.User).filter(database.User.id == user_id).first()
    if user is None or not user.is_active or user.must_reset_password:
        raise HTTPException(status_code=401, detail="Account is unavailable")
    return user


def require_roles(*allowed_roles: str):
    def role_dependency(user: database.User = Depends(get_current_user)) -> database.User:
        if user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="You do not have permission for this action")
        return user

    return role_dependency


app.include_router(create_timetable_router(get_db, get_current_user))
app.include_router(
    create_schedule_changes_router(
        get_db,
        get_current_user,
        require_roles("Admin"),
        commit_or_raise,
    )
)
app.include_router(
    create_timetable_admin_router(get_db, require_roles("Admin"), commit_or_raise)
)
app.include_router(
    create_study_syllabus_router(
        get_db,
        get_current_user,
        require_roles("Admin"),
        commit_or_raise,
    )
)
app.include_router(create_materials_router(get_current_user))
app.include_router(create_community_router(get_db, get_current_user, commit_or_raise))


def _user_can_manage(user: database.User, owner_id: Optional[int]) -> bool:
    return user.role == "Admin" or owner_id == user.id


def _missing_thing_response(item: database.MissingThing, user: database.User) -> MissingThingResponse:
    response = MissingThingResponse.model_validate(item)
    return response.model_copy(
        update={
            "can_manage": _user_can_manage(user, item.user_id),
            "image_url": f"/api/missing-things/{item.id}/image" if item.image_filename else None,
        }
    )


def bootstrap_admin() -> None:
    email = os.getenv("CAMPUSSYNC_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("CAMPUSSYNC_ADMIN_PASSWORD", "")
    if not email and not password:
        return
    if not email or not password:
        raise RuntimeError("Set both CAMPUSSYNC_ADMIN_EMAIL and CAMPUSSYNC_ADMIN_PASSWORD")
    if not re.fullmatch(r"[^@\s]+@vit\.edu", email):
        raise RuntimeError("CAMPUSSYNC_ADMIN_EMAIL must be a @vit.edu address")
    if len(password) < 12:
        raise RuntimeError("CAMPUSSYNC_ADMIN_PASSWORD must be at least 12 characters")

    db = database.SessionLocal()
    try:
        admin = db.query(database.User).filter(database.User.role == "Admin").first()
        if admin:
            return
        existing = db.query(database.User).filter(func.lower(database.User.email) == email).first()
        if existing:
            raise RuntimeError("Bootstrap email belongs to an existing non-admin account")
        db.add(
            database.User(
                name="CampusSync Administrator",
                email=email,
                password_hash=database.hash_password(password),
                role="Admin",
                is_active=True,
                must_reset_password=False,
            )
        )
        commit_or_raise(db)
    finally:
        db.close()


@app.on_event("startup")
def initialize_database() -> None:
    # Importing main.py does not touch the SQLite database. These operations
    # run only when the application is actually started.
    database.Base.metadata.create_all(bind=database.engine)
    database.migrate_schema()
    cleanup_db = database.SessionLocal()
    try:
        if purge_expired_pulse_responses(cleanup_db):
            commit_or_raise(cleanup_db)
    finally:
        cleanup_db.close()
    bootstrap_admin()


@app.get("/", include_in_schema=False)
def serve_frontend():
    if not FRONTEND_FILE.is_file():
        raise HTTPException(status_code=404, detail="CampusSync frontend is not installed")
    return FileResponse(FRONTEND_FILE)


@app.get("/api.js", include_in_schema=False)
def serve_bridge():
    if not BRIDGE_FILE.is_file():
        raise HTTPException(status_code=404, detail="CampusSync API bridge is not installed")
    return FileResponse(BRIDGE_FILE, media_type="application/javascript")


@app.get("/app-shell.css", include_in_schema=False)
def serve_app_shell_css():
    if not APP_SHELL_CSS_FILE.is_file():
        raise HTTPException(status_code=404, detail="CampusSync app styles are not installed")
    return FileResponse(APP_SHELL_CSS_FILE, media_type="text/css")


@app.get("/app-shell.js", include_in_schema=False)
def serve_app_shell_js():
    if not APP_SHELL_JS_FILE.is_file():
        raise HTTPException(status_code=404, detail="CampusSync app shell is not installed")
    return FileResponse(APP_SHELL_JS_FILE, media_type="application/javascript")


@app.post("/api/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user: UserRegister, db: Session = Depends(get_db)):
    email = normalized_email(user.email)
    name = user.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name cannot be blank")

    prn = (user.prn or "").strip() or None
    if user.role == "Student":
        if not prn or not re.fullmatch(r"\d{6,15}", prn):
            raise HTTPException(status_code=422, detail="Student PRN must contain 6–15 digits")
        if db.query(database.User).filter(database.User.prn == prn).first():
            raise HTTPException(status_code=409, detail="An account with this PRN already exists")
    else:
        prn = None

    if db.query(database.User).filter(func.lower(database.User.email) == email).first():
        raise HTTPException(status_code=409, detail="Account with this email already exists")

    db_user = database.User(
        name=name,
        email=email,
        password_hash=database.hash_password(user.password),
        role=user.role,
        prn=prn,
        is_active=True,
        must_reset_password=False,
    )
    db.add(db_user)
    commit_or_raise(db)
    db.refresh(db_user)
    return db_user


@app.post("/api/login", response_model=AuthResponse)
def login_user(credentials: UserLogin, db: Session = Depends(get_db)):
    email = normalized_email(credentials.email)
    user = db.query(database.User).filter(func.lower(database.User.email) == email).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.must_reset_password:
        raise HTTPException(status_code=403, detail="Imported account requires setup")
    if not database.verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(access_token=create_access_token(user.id), user=user)


@app.post("/api/account/complete-setup", response_model=AuthResponse)
def complete_imported_account_setup(
    setup: AccountSetup,
    db: Session = Depends(get_db),
):
    token_hash = hashlib.sha256(setup.setup_token.encode("utf-8")).hexdigest()
    user = (
        db.query(database.User)
        .filter(database.User.password_setup_token_hash == token_hash)
        .first()
    )
    if (
        user is None
        or not user.is_active
        or not user.must_reset_password
        or user.password_setup_expires_at is None
        or user.password_setup_expires_at <= datetime.utcnow()
    ):
        raise HTTPException(status_code=400, detail="Account setup token is invalid or expired")

    user.password_hash = database.hash_password(setup.password)
    user.must_reset_password = False
    user.password_setup_token_hash = None
    user.password_setup_expires_at = None
    commit_or_raise(db)
    db.refresh(user)
    return AuthResponse(access_token=create_access_token(user.id), user=user)


@app.get("/api/me", response_model=UserResponse)
def get_current_profile(user: database.User = Depends(get_current_user)):
    return user


@app.get("/api/users", response_model=List[UserResponse])
def get_all_users(
    db: Session = Depends(get_db),
    _admin: database.User = Depends(require_roles("Admin")),
):
    return db.query(database.User).order_by(database.User.id).all()


@app.post("/api/admin/upload-csv")
async def upload_csv_dataset(
    dataset: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _admin: database.User = Depends(require_roles("Admin")),
):
    try:
        content = await file.read(MAX_CSV_BYTES + 1)
        rows = parse_csv(dataset, content)
        result = ingest_rows(db, dataset, rows, apply=True)
        commit_or_raise(db)
        return {"dataset": dataset.strip().lower(), **result}
    except CsvImportError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("CSV import database operation failed")
        raise HTTPException(status_code=500, detail="CSV import database operation failed") from exc
    finally:
        await file.close()


@app.get("/api/tasks", response_model=List[TaskResponse])
def get_all_tasks(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    return (
        db.query(database.Task)
        .filter(database.Task.user_id == user.id)
        .order_by(database.Task.id)
        .all()
    )


@app.post("/api/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_new_task(
    task: TaskCreate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    task_date = normalized_date(task.due_date)
    db_task = database.Task(
        name=task.name.strip(),
        due_date=task_date,
        priority=task.priority,
        task_type=task.task_type,
        reminder_offset=(task.reminder_offset or None),
        is_done=False,
        user_id=user.id,
    )
    db.add(db_task)
    commit_or_raise(db)
    db.refresh(db_task)
    return db_task


@app.patch("/api/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    changes: TaskUpdate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    task = db.query(database.Task).filter(database.Task.id == task_id).first()
    if task is None or not _user_can_manage(user, task.user_id):
        raise HTTPException(status_code=404, detail="Task not found")
    data = changes.model_dump(exclude_unset=True)
    if "name" in data:
        data["name"] = data["name"].strip()
        if not data["name"]:
            raise HTTPException(status_code=422, detail="Task name cannot be blank")
    if "due_date" in data:
        data["due_date"] = normalized_date(data["due_date"])
    for key, value in data.items():
        setattr(task, key, value)
    commit_or_raise(db)
    db.refresh(task)
    return task


@app.delete("/api/tasks/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    task = db.query(database.Task).filter(database.Task.id == task_id).first()
    if task is None or not _user_can_manage(user, task.user_id):
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    commit_or_raise(db)
    return {"deleted": True}


@app.delete("/api/tasks")
def clear_user_tasks(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    db.query(database.Task).filter(database.Task.user_id == user.id).delete(synchronize_session=False)
    commit_or_raise(db)
    return {"deleted": True}


@app.get("/api/tasks/summary", response_model=TaskSummary)
def get_task_summary(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    total = db.query(func.count(database.Task.id)).filter(database.Task.user_id == user.id).scalar() or 0
    done = (
        db.query(func.count(database.Task.id))
        .filter(database.Task.user_id == user.id, database.Task.is_done.is_(True))
        .scalar()
        or 0
    )
    return TaskSummary(total=total, done=done, pending=total - done)


@app.get("/api/classes", response_model=List[ClassResponse])
def get_classes(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    return (
        db.query(database.ClassSchedule)
        .filter((database.ClassSchedule.user_id == user.id) | (database.ClassSchedule.user_id.is_(None)))
        .order_by(database.ClassSchedule.id)
        .all()
    )


@app.post("/api/classes", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
def create_class(
    item: ClassCreate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    db_item = database.ClassSchedule(
        name=item.name.strip(),
        day_of_week=(item.day_of_week or None),
        time=validate_time(item.time),
        room=(item.room or None),
        item_type=item.item_type,
        item_date=normalized_date(item.item_date),
        user_id=None if user.role == "Admin" else user.id,
    )
    db.add(db_item)
    commit_or_raise(db)
    db.refresh(db_item)
    return db_item


@app.delete("/api/classes/{item_id}")
def delete_class(
    item_id: int,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    item = db.query(database.ClassSchedule).filter(database.ClassSchedule.id == item_id).first()
    if item is None or not _user_can_manage(user, item.user_id):
        raise HTTPException(status_code=404, detail="Schedule item not found")
    db.delete(item)
    commit_or_raise(db)
    return {"deleted": True}


@app.delete("/api/classes")
def clear_user_classes(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    db.query(database.ClassSchedule).filter(database.ClassSchedule.user_id == user.id).delete(
        synchronize_session=False
    )
    commit_or_raise(db)
    return {"deleted": True}


@app.get("/api/events", response_model=List[EventResponse])
def get_events(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    return (
        db.query(database.Event)
        .filter((database.Event.user_id == user.id) | (database.Event.user_id.is_(None)))
        .order_by(database.Event.id)
        .all()
    )


@app.post("/api/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(
    item: EventCreate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    db_item = database.Event(
        name=item.name.strip(),
        club_name=(item.club_name or None),
        time=validate_time(item.time),
        event_date=normalized_date(item.event_date),
        duration_minutes=item.duration_minutes,
        room=(item.room or None),
        user_id=None if user.role == "Admin" else user.id,
    )
    db.add(db_item)
    commit_or_raise(db)
    db.refresh(db_item)
    return db_item


@app.delete("/api/events/{event_id}")
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    item = db.query(database.Event).filter(database.Event.id == event_id).first()
    if item is None or not _user_can_manage(user, item.user_id):
        raise HTTPException(status_code=404, detail="Event not found")
    db.delete(item)
    commit_or_raise(db)
    return {"deleted": True}


@app.delete("/api/events")
def clear_user_events(db: Session = Depends(get_db), user: database.User = Depends(get_current_user)):
    db.query(database.Event).filter(database.Event.user_id == user.id).delete(synchronize_session=False)
    commit_or_raise(db)
    return {"deleted": True}


@app.get("/api/announcements", response_model=List[AnnouncementResponse])
def get_all_announcements(
    db: Session = Depends(get_db),
    _user: database.User = Depends(get_current_user),
):
    return db.query(database.Announcement).order_by(database.Announcement.id.desc()).all()


@app.post(
    "/api/announcements",
    response_model=AnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_announcement(
    announcement: AnnouncementCreate,
    db: Session = Depends(get_db),
    user: database.User = Depends(require_roles("Faculty / CR", "Admin")),
):
    message = announcement.message.strip()
    title = announcement.title.strip() if announcement.title else None
    if not message:
        raise HTTPException(status_code=422, detail="Announcement cannot be blank")
    if (
        announcement.event_start_at is not None
        and announcement.event_end_at is not None
        and announcement.event_end_at <= announcement.event_start_at
    ):
        raise HTTPException(status_code=422, detail="Event end must be after its start")
    db_announcement = database.Announcement(
        posted_by=user.name,
        message=message,
        title=title,
        category=announcement.category.strip() if announcement.category else None,
        organizer=announcement.organizer.strip() if announcement.organizer else None,
        audience=announcement.audience.strip() if announcement.audience else None,
        source_channel=announcement.source_channel,
        source_reference=announcement.source_reference.strip() if announcement.source_reference else None,
        source_published_at=announcement.source_published_at,
        event_label=announcement.event_label.strip() if announcement.event_label else None,
        event_start_at=(announcement.event_start_at.isoformat() if announcement.event_start_at else None),
        event_end_at=(announcement.event_end_at.isoformat() if announcement.event_end_at else None),
        event_mode=announcement.event_mode.strip() if announcement.event_mode else None,
        registration_url=(str(announcement.registration_url) if announcement.registration_url else None),
        contact_info=announcement.contact_info.strip() if announcement.contact_info else None,
        details=[section.model_dump() for section in announcement.details],
        user_id=user.id,
        created_at=datetime.utcnow(),
    )
    db.add(db_announcement)
    commit_or_raise(db)
    db.refresh(db_announcement)
    return db_announcement


@app.delete("/api/announcements/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    announcement = (
        db.query(database.Announcement)
        .filter(database.Announcement.id == announcement_id)
        .first()
    )
    if announcement is None or not _user_can_manage(user, announcement.user_id):
        raise HTTPException(status_code=404, detail="Announcement not found")
    db.delete(announcement)
    commit_or_raise(db)
    return {"deleted": True}


@app.get("/api/exams", response_model=List[ExamScheduleResponse])
def get_exam_schedules(
    campus: Optional[str] = Query(default=None, max_length=80),
    branch: Optional[str] = Query(default=None, max_length=80),
    division: Optional[str] = Query(default=None, max_length=40),
    lab_batch: Optional[str] = Query(default=None, max_length=40),
    language_group: Optional[str] = Query(default=None, max_length=40),
    academic_year: Optional[str] = Query(default=None, max_length=24),
    term: Optional[str] = Query(default=None, max_length=24),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: database.User = Depends(get_current_user),
):
    """List official exam entries that apply globally or to the selected timetable cohort."""
    query = db.query(database.ExamSchedule)
    for column_name, value in (
        ("campus", campus),
        ("branch", branch),
        ("division", division),
        ("lab_batch", lab_batch),
        ("language_group", language_group),
        ("academic_year", academic_year),
        ("term", term),
    ):
        column = getattr(database.ExamSchedule, column_name)
        normalized_value = value.strip() if value else None
        if normalized_value:
            query = query.filter(or_(column.is_(None), column == normalized_value))
        else:
            query = query.filter(column.is_(None))
    return (
        query.order_by(
            database.ExamSchedule.exam_date.asc(),
            database.ExamSchedule.start_time.asc(),
            database.ExamSchedule.id.asc(),
        )
        .limit(limit)
        .all()
    )


@app.put("/api/admin/exams", response_model=ExamScheduleResponse)
def upsert_exam_schedule(
    item: ExamScheduleUpsert,
    db: Session = Depends(get_db),
    admin: database.User = Depends(require_roles("Admin")),
):
    """Create or update one official exam schedule row by its stable source key."""
    title = item.title.strip()
    source_key = item.source_key.strip()
    if not title or not source_key:
        raise HTTPException(status_code=422, detail="Title and source key cannot be blank")
    if item.start_time and item.end_time and item.end_time <= item.start_time:
        raise HTTPException(status_code=422, detail="Exam end time must be after its start time")
    values = {
        "title": title,
        "exam_type": item.exam_type,
        "course_code": item.course_code.strip() if item.course_code else None,
        "course_name": item.course_name.strip() if item.course_name else None,
        "exam_date": item.exam_date,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "venue": item.venue.strip() if item.venue else None,
        "instructions": item.instructions.strip() if item.instructions else None,
        "status": item.status,
        "campus": item.campus.strip() if item.campus else None,
        "branch": item.branch.strip() if item.branch else None,
        "division": item.division.strip() if item.division else None,
        "lab_batch": item.lab_batch.strip() if item.lab_batch else None,
        "language_group": item.language_group.strip() if item.language_group else None,
        "academic_year": item.academic_year.strip() if item.academic_year else None,
        "term": item.term.strip() if item.term else None,
        "source_key": source_key,
        "source_channel": item.source_channel,
        "source_reference": item.source_reference.strip() if item.source_reference else None,
        "source_url": str(item.source_url) if item.source_url else None,
        "source_published_at": item.source_published_at,
    }
    schedule = (
        db.query(database.ExamSchedule)
        .filter(database.ExamSchedule.source_key == source_key)
        .first()
    )
    if schedule is None:
        schedule = database.ExamSchedule(**values, created_by=admin.id)
        db.add(schedule)
    else:
        for field, value in values.items():
            setattr(schedule, field, value)
        schedule.updated_at = datetime.utcnow()
    commit_or_raise(db)
    db.refresh(schedule)
    return schedule


@app.get("/api/exam-programs/{program_key}", response_model=ExamProgramResponse)
def get_exam_program(
    program_key: str,
    db: Session = Depends(get_db),
    _user: database.User = Depends(get_current_user),
):
    program = (
        db.query(database.ExamProgram)
        .filter(database.ExamProgram.program_key == program_key)
        .first()
    )
    if program is None:
        raise HTTPException(status_code=404, detail="Exam information not found")
    return program


@app.put("/api/admin/exam-programs/{program_key}", response_model=ExamProgramResponse)
def upsert_exam_program(
    program_key: str,
    item: ExamProgramUpsert,
    db: Session = Depends(get_db),
    _admin: database.User = Depends(require_roles("Admin")),
):
    key = program_key.strip().lower()
    if not re.fullmatch(r"[a-z0-9-]{1,64}", key):
        raise HTTPException(status_code=422, detail="Program key must contain lowercase letters, digits, or hyphens")
    title = item.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Exam program title cannot be blank")
    if item.date_start and item.date_end and item.date_end < item.date_start:
        raise HTTPException(status_code=422, detail="Exam window end date must be on or after its start date")
    if item.duration_min is not None and item.duration_max is not None and item.duration_max < item.duration_min:
        raise HTTPException(status_code=422, detail="Maximum duration must be at least the minimum duration")
    values = {
        "title": title,
        "date_start": item.date_start,
        "date_end": item.date_end,
        "format_label": item.format_label.strip() if item.format_label else None,
        "venue_note": item.venue_note.strip() if item.venue_note else None,
        "slot_note": item.slot_note.strip() if item.slot_note else None,
        "eligibility_note": item.eligibility_note.strip() if item.eligibility_note else None,
        "duration_min": item.duration_min,
        "duration_max": item.duration_max,
        "total_marks": item.total_marks,
        "scoring_note": item.scoring_note.strip() if item.scoring_note else None,
        "proctoring_note": item.proctoring_note.strip() if item.proctoring_note else None,
        "modules": [module.model_dump() for module in item.modules],
        "requirements": [text.strip() for text in item.requirements if text.strip()],
        "test_rules": [text.strip() for text in item.test_rules if text.strip()],
        "start_steps": [text.strip() for text in item.start_steps if text.strip()],
        "prep_resources": [text.strip() for text in item.prep_resources if text.strip()],
        "clarifications": [text.strip() for text in item.clarifications if text.strip()],
        "sources": [source.model_dump() for source in item.sources],
        "status": item.status,
    }
    program = (
        db.query(database.ExamProgram)
        .filter(database.ExamProgram.program_key == key)
        .first()
    )
    if program is None:
        program = database.ExamProgram(program_key=key, **values)
        db.add(program)
    else:
        for field, value in values.items():
            setattr(program, field, value)
        program.updated_at = datetime.utcnow()
    commit_or_raise(db)
    db.refresh(program)
    return program


@app.get("/api/missing-things", response_model=List[MissingThingResponse])
def get_missing_things(
    status_filter: Literal["Open", "Resolved", "All"] = Query(default="Open", alias="status"),
    item_type: Literal["Lost", "Found", "All"] = Query(default="All"),
    q: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10_000),
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    query = db.query(database.MissingThing)
    if status_filter != "All":
        query = query.filter(database.MissingThing.status == status_filter)
    if item_type != "All":
        query = query.filter(database.MissingThing.item_type == item_type)
    term = (q or "").strip()
    if term:
        if len(term) < 2:
            raise HTTPException(status_code=422, detail="Search requires at least two characters")
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        query = query.filter(
            or_(
                database.MissingThing.item_name.ilike(pattern, escape="\\"),
                database.MissingThing.category.ilike(pattern, escape="\\"),
                database.MissingThing.description.ilike(pattern, escape="\\"),
                database.MissingThing.location.ilike(pattern, escape="\\"),
            )
        )
    items = (
        query.order_by(database.MissingThing.created_at.desc(), database.MissingThing.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_missing_thing_response(item, user) for item in items]


@app.post(
    "/api/missing-things",
    response_model=MissingThingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_missing_thing(
    item: MissingThingCreate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    values = {
        "item_type": item.item_type,
        "item_name": item.item_name.strip(),
        "category": item.category.strip() if item.category else None,
        "description": item.description.strip(),
        "location": item.location.strip(),
        "item_date": item.item_date,
        "time_note": item.time_note.strip() if item.time_note else None,
        "contact_instructions": (
            item.contact_instructions.strip() if item.contact_instructions else None
        ),
        "source_channel": item.source_channel,
        "source_reference": item.source_reference.strip() if item.source_reference else None,
        "reported_by": user.name,
        "user_id": user.id,
    }
    if not values["item_name"] or not values["description"] or not values["location"]:
        raise HTTPException(status_code=422, detail="Item, description and location are required")
    missing_thing = database.MissingThing(**values)
    db.add(missing_thing)
    commit_or_raise(db)
    db.refresh(missing_thing)
    return _missing_thing_response(missing_thing, user)


@app.get("/api/missing-things/{item_id}/image", include_in_schema=False)
def get_missing_thing_image(
    item_id: int,
    db: Session = Depends(get_db),
    _user: database.User = Depends(get_current_user),
):
    missing_thing = (
        db.query(database.MissingThing)
        .filter(database.MissingThing.id == item_id)
        .first()
    )
    if missing_thing is None or not missing_thing.image_filename:
        raise HTTPException(status_code=404, detail="Item photo not found")
    filename = Path(missing_thing.image_filename).name
    if filename != missing_thing.image_filename:
        raise HTTPException(status_code=404, detail="Item photo not found")
    image_path = MISSING_THINGS_IMAGE_DIR / filename
    if not image_path.is_file() or image_path.suffix.lower() != ".png":
        raise HTTPException(status_code=404, detail="Item photo not found")
    return FileResponse(image_path, media_type="image/png")


@app.patch("/api/missing-things/{item_id}/status", response_model=MissingThingResponse)
def update_missing_thing_status(
    item_id: int,
    update: MissingThingStatusUpdate,
    db: Session = Depends(get_db),
    user: database.User = Depends(get_current_user),
):
    missing_thing = (
        db.query(database.MissingThing)
        .filter(database.MissingThing.id == item_id)
        .first()
    )
    if missing_thing is None or not _user_can_manage(user, missing_thing.user_id):
        raise HTTPException(status_code=404, detail="Missing item not found")
    missing_thing.status = update.status
    commit_or_raise(db)
    db.refresh(missing_thing)
    return _missing_thing_response(missing_thing, user)
