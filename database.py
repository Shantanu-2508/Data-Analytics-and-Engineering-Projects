"""SQLAlchemy models and additive SQLite migrations for CampusSync.

The migration function is called by the FastAPI startup hook. Importing this
module alone never creates or changes the database.
"""

import base64
import hashlib
import os
import secrets
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Date,
    ForeignKey,
    Integer,
    Index,
    JSON,
    String,
    UniqueConstraint,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker


SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL", "sqlite:///./campussync.db"
)
_connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=_connect_args)

if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def hash_password(password: str) -> str:
    """Hash a password with salted PBKDF2 using Python's standard library."""
    iterations = 600_000
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    salt_text = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    digest_text = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"pbkdf2_sha256${iterations}${salt_text}${digest_text}"


def verify_password(password: str, encoded_hash: str | None) -> bool:
    if not encoded_hash:
        return False
    try:
        scheme, iteration_text, salt_text, digest_text = encoded_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iteration_text)
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        salt = base64.urlsafe_b64decode(salt_text + "=" * (-len(salt_text) % 4))
        expected = base64.urlsafe_b64decode(digest_text + "=" * (-len(digest_text) % 4))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    email = Column(String(254), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    # Kept only to read and securely migrate the original plaintext column.
    # migrate_schema hashes its contents and sets this column to NULL.
    legacy_password = Column("password", String, nullable=True)
    prn = Column(String(32), nullable=True)
    role = Column(String(32), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    must_reset_password = Column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    password_setup_token_hash = Column(String(64), nullable=True, index=True)
    password_setup_expires_at = Column(DateTime, nullable=True)

    tasks = relationship("Task", back_populates="user")
    schedule_items = relationship("ClassSchedule", back_populates="user")
    events = relationship("Event", back_populates="user")
    announcements = relationship("Announcement", back_populates="user")
    missing_reports = relationship("MissingThing", back_populates="user")


class ClassSchedule(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    day_of_week = Column(String(20), nullable=True)
    time = Column(String(5), nullable=True)
    room = Column(String(120), nullable=True)
    item_type = Column(String(24), nullable=False, default="Class", server_default="Class")
    item_date = Column(String(10), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    user = relationship("User", back_populates="schedule_items")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(300), nullable=False)
    due_date = Column(String(10), nullable=True)
    priority = Column(String(16), nullable=False, default="Medium", server_default="Medium")
    is_done = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    task_type = Column(String(24), nullable=False, default="Task", server_default="Task")
    reminder_offset = Column(String(24), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    user = relationship("User", back_populates="tasks")


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    club_name = Column(String(160), nullable=True)
    time = Column(String(5), nullable=True)
    event_date = Column(String(10), nullable=True)
    duration_minutes = Column(Integer, nullable=False, default=60, server_default="60")
    room = Column(String(120), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    user = relationship("User", back_populates="events")


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, index=True)
    posted_by = Column(String(200), nullable=False)
    message = Column(String(2000), nullable=False)
    title = Column(String(200), nullable=True)
    category = Column(String(64), nullable=True)
    organizer = Column(String(160), nullable=True)
    audience = Column(String(160), nullable=True)
    source_channel = Column(String(24), nullable=True)
    source_reference = Column(String(300), nullable=True)
    source_published_at = Column(Date, nullable=True)
    event_label = Column(String(160), nullable=True)
    event_start_at = Column(String(40), nullable=True)
    event_end_at = Column(String(40), nullable=True)
    event_mode = Column(String(60), nullable=True)
    registration_url = Column(String(500), nullable=True)
    contact_info = Column(String(300), nullable=True)
    details = Column(JSON, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=True, default=datetime.utcnow)

    user = relationship("User", back_populates="announcements")


class ScheduleChange(Base):
    """A dated, cohort-scoped timetable notice, separate from recurring classes."""

    __tablename__ = "schedule_changes"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    message = Column(String(2000), nullable=False)
    change_type = Column(String(32), nullable=False, index=True)
    effective_from = Column(Date, nullable=False, index=True)
    effective_to = Column(Date, nullable=False, index=True)
    campus = Column(String(80), nullable=True, index=True)
    academic_year = Column(String(16), nullable=True)
    term = Column(String(16), nullable=True)
    branch = Column(String(16), nullable=True, index=True)
    division = Column(String(16), nullable=True, index=True)
    lab_batch = Column(String(16), nullable=True)
    language_group = Column(String(16), nullable=True)
    subject = Column(String(200), nullable=True)
    subject_code = Column(String(40), nullable=True)
    slot_type = Column(String(40), nullable=True)
    old_start_time = Column(String(5), nullable=True)
    start_time = Column(String(5), nullable=True)
    end_time = Column(String(5), nullable=True)
    old_room = Column(String(120), nullable=True)
    room = Column(String(120), nullable=True)
    mode = Column(String(80), nullable=True)
    source_channel = Column(String(24), nullable=False, default="Manual", server_default="Manual")
    source_reference = Column(String(300), nullable=True)
    source_published_at = Column(Date, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default=text("1"), index=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class TimetableImportPreview(Base):
    __tablename__ = "timetable_import_previews"

    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    source_file = Column(String(240), nullable=False)
    source_hash = Column(String(64), nullable=False)
    replace_existing = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    preview_data = Column(JSON, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False, index=True)


class CommunityPulseResponse(Base):
    """Account-unlinked, fixed-choice feedback used for cohort aggregates."""

    __tablename__ = "community_pulse_responses"

    id = Column(Integer, primary_key=True, index=True)
    survey_key = Column(String(48), nullable=False)
    survey_period = Column(String(7), nullable=False)
    branch = Column(String(16), nullable=False)
    division = Column(String(16), nullable=False)
    answer = Column(String(32), nullable=False)
    browser_token_hash = Column(String(64), nullable=False)
    submitted_on = Column(Date, nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint(
            "survey_key", "survey_period", "browser_token_hash",
            name="uq_community_pulse_browser_period",
        ),
        Index("ix_community_pulse_aggregate", "survey_period", "branch", "division"),
    )


class TimetableImportAudit(Base):
    __tablename__ = "timetable_import_audits"

    id = Column(Integer, primary_key=True, index=True)
    source_file = Column(String(240), nullable=False)
    source_hash = Column(String(64), nullable=False, index=True)
    academic_year = Column(String(24), nullable=True)
    term = Column(String(24), nullable=True)
    row_count = Column(Integer, nullable=False)
    inserted_count = Column(Integer, nullable=False)
    updated_count = Column(Integer, nullable=False)
    skipped_count = Column(Integer, nullable=False)
    replaced_count = Column(Integer, nullable=False, default=0, server_default="0")
    cohorts_json = Column(JSON, nullable=False, default=list)
    replace_existing = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    imported_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    imported_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)


class MissingThing(Base):
    __tablename__ = "missing_things"

    id = Column(Integer, primary_key=True, index=True)
    item_type = Column(String(8), nullable=False, index=True)
    item_name = Column(String(160), nullable=False)
    category = Column(String(60), nullable=True)
    description = Column(String(1000), nullable=False)
    location = Column(String(180), nullable=False)
    item_date = Column(Date, nullable=True)
    time_note = Column(String(80), nullable=True)
    contact_instructions = Column(String(240), nullable=True)
    source_channel = Column(String(24), nullable=True)
    source_reference = Column(String(300), nullable=True)
    image_filename = Column(String(160), nullable=True)
    status = Column(String(16), nullable=False, default="Open", server_default="Open", index=True)
    reported_by = Column(String(160), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship("User", back_populates="missing_reports")


class ExamSchedule(Base):
    __tablename__ = "exam_schedules"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    exam_type = Column(String(40), nullable=False, default="Other", server_default="Other")
    course_code = Column(String(40), nullable=True)
    course_name = Column(String(200), nullable=True)
    exam_date = Column(Date, nullable=False, index=True)
    start_time = Column(String(5), nullable=True)
    end_time = Column(String(5), nullable=True)
    venue = Column(String(180), nullable=True)
    instructions = Column(String(1200), nullable=True)
    status = Column(String(20), nullable=False, default="Scheduled", server_default="Scheduled")
    campus = Column(String(80), nullable=True, index=True)
    branch = Column(String(80), nullable=True, index=True)
    division = Column(String(40), nullable=True, index=True)
    lab_batch = Column(String(40), nullable=True, index=True)
    language_group = Column(String(40), nullable=True, index=True)
    academic_year = Column(String(24), nullable=True)
    term = Column(String(24), nullable=True)
    source_key = Column(String(300), nullable=False, unique=True, index=True)
    source_channel = Column(String(24), nullable=False, default="Manual", server_default="Manual")
    source_reference = Column(String(300), nullable=True)
    source_url = Column(String(500), nullable=True)
    source_published_at = Column(Date, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExamProgram(Base):
    __tablename__ = "exam_programs"

    id = Column(Integer, primary_key=True, index=True)
    program_key = Column(String(64), nullable=False, unique=True, index=True)
    title = Column(String(200), nullable=False)
    date_start = Column(Date, nullable=True)
    date_end = Column(Date, nullable=True)
    format_label = Column(String(100), nullable=True)
    venue_note = Column(String(500), nullable=True)
    slot_note = Column(String(500), nullable=True)
    eligibility_note = Column(String(500), nullable=True)
    duration_min = Column(Integer, nullable=True)
    duration_max = Column(Integer, nullable=True)
    total_marks = Column(Integer, nullable=True)
    scoring_note = Column(String(800), nullable=True)
    proctoring_note = Column(String(500), nullable=True)
    modules = Column(JSON, nullable=False, default=list)
    requirements = Column(JSON, nullable=False, default=list)
    test_rules = Column(JSON, nullable=False, default=list)
    start_steps = Column(JSON, nullable=False, default=list)
    prep_resources = Column(JSON, nullable=False, default=list)
    clarifications = Column(JSON, nullable=False, default=list)
    sources = Column(JSON, nullable=False, default=list)
    status = Column(String(20), nullable=False, default="Scheduled", server_default="Scheduled")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class StudySyllabus(Base):
    """Published course-oriented syllabus catalog for an academic year."""

    __tablename__ = "study_syllabi"

    id = Column(Integer, primary_key=True, index=True)
    academic_year = Column(String(24), nullable=False, unique=True, index=True)
    program = Column(String(120), nullable=False)
    department = Column(String(200), nullable=False)
    institute = Column(String(200), nullable=False)
    pattern = Column(String(40), nullable=True)
    document_title = Column(String(240), nullable=False)
    source_file = Column(String(240), nullable=False)
    source_revision = Column(String(60), nullable=True)
    issue = Column(String(160), nullable=True)
    source_page_count = Column(Integer, nullable=False)
    course_count = Column(Integer, nullable=False)
    detailed_course_count = Column(Integer, nullable=False)
    program_outcomes = Column(JSON, nullable=False, default=list)
    notes = Column(JSON, nullable=False, default=list)
    source_pages = Column(JSON, nullable=False, default=dict)
    courses = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


# Existing tables are upgraded only by adding nullable or defaulted columns.
# Old user passwords are re-hashed and cleared in the same transaction.
_ADDITIVE_COLUMNS = {
    "users": {
        "password_hash": "VARCHAR(255)",
        "is_active": "BOOLEAN NOT NULL DEFAULT 1",
        "must_reset_password": "BOOLEAN NOT NULL DEFAULT 0",
        "password_setup_token_hash": "VARCHAR(64)",
        "password_setup_expires_at": "DATETIME",
    },
    "classes": {
        "item_type": "VARCHAR(24) NOT NULL DEFAULT 'Class'",
        "item_date": "VARCHAR(10)",
        "user_id": "INTEGER REFERENCES users(id)",
    },
    "tasks": {
        "task_type": "VARCHAR(24) NOT NULL DEFAULT 'Task'",
        "reminder_offset": "VARCHAR(24)",
        "user_id": "INTEGER REFERENCES users(id)",
    },
    "events": {
        "event_date": "VARCHAR(10)",
        "duration_minutes": "INTEGER NOT NULL DEFAULT 60",
        "room": "VARCHAR(120)",
        "user_id": "INTEGER REFERENCES users(id)",
    },
    "announcements": {
        "user_id": "INTEGER REFERENCES users(id)",
        "created_at": "DATETIME",
        "title": "VARCHAR(200)",
        "category": "VARCHAR(64)",
        "organizer": "VARCHAR(160)",
        "audience": "VARCHAR(160)",
        "source_channel": "VARCHAR(24)",
        "source_reference": "VARCHAR(300)",
        "source_published_at": "DATE",
        "event_label": "VARCHAR(160)",
        "event_start_at": "VARCHAR(40)",
        "event_end_at": "VARCHAR(40)",
        "event_mode": "VARCHAR(60)",
        "registration_url": "VARCHAR(500)",
        "contact_info": "VARCHAR(300)",
        "details": "JSON",
    },
    "missing_things": {
        "source_channel": "VARCHAR(24)",
        "source_reference": "VARCHAR(300)",
        "image_filename": "VARCHAR(160)",
    },
}


def migrate_schema() -> None:
    """Apply idempotent, additive upgrades without dropping existing rows."""
    if not SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        return

    with engine.begin() as connection:
        table_names = set(inspect(connection).get_table_names())
        for table_name, additions in _ADDITIVE_COLUMNS.items():
            if table_name not in table_names:
                continue
            existing = {column["name"] for column in inspect(connection).get_columns(table_name)}
            for column_name, sql_type in additions.items():
                if column_name not in existing:
                    connection.execute(
                        text(f'ALTER TABLE "{table_name}" ADD COLUMN "{column_name}" {sql_type}')
                    )

        if "users" in table_names:
            user_columns = {column["name"] for column in inspect(connection).get_columns("users")}
            if "password" in user_columns and "password_hash" in user_columns:
                legacy_users = connection.execute(
                    text("SELECT id, password, password_hash FROM users WHERE password IS NOT NULL")
                ).mappings().all()
                for row in legacy_users:
                    migrated_hash = row["password_hash"] or hash_password(row["password"])
                    connection.execute(
                        text("UPDATE users SET password_hash=:password_hash, password=NULL WHERE id=:id"),
                        {"password_hash": migrated_hash, "id": row["id"]},
                    )

            duplicate_email = connection.execute(
                text("SELECT lower(email) FROM users GROUP BY lower(email) HAVING count(*) > 1 LIMIT 1")
            ).first()
            if duplicate_email:
                raise RuntimeError(
                    "Cannot add normalized-email uniqueness: duplicate user emails differ only by case."
                )
            duplicate_prn = connection.execute(
                text("SELECT prn FROM users WHERE prn IS NOT NULL AND trim(prn) <> '' "
                     "GROUP BY prn HAVING count(*) > 1 LIMIT 1")
            ).first()
            if duplicate_prn:
                raise RuntimeError("Cannot add PRN uniqueness: duplicate PRNs exist in users.")
            connection.execute(
                text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_normalized ON users(lower(email))")
            )
            connection.execute(
                text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_prn "
                     "ON users(prn) WHERE prn IS NOT NULL AND trim(prn) <> ''")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_users_password_setup_token_hash "
                     "ON users(password_setup_token_hash)")
            )

        for table_name, column_name, index_name in (
            ("classes", "user_id", "ix_classes_user_id"),
            ("tasks", "user_id", "ix_tasks_user_id"),
            ("events", "user_id", "ix_events_user_id"),
            ("announcements", "user_id", "ix_announcements_user_id"),
        ):
            if table_name in table_names:
                connection.execute(
                    text(f'CREATE INDEX IF NOT EXISTS "{index_name}" ON "{table_name}"("{column_name}")')
                )


