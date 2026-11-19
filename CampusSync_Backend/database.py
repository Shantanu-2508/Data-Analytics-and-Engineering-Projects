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
    ForeignKey,
    Integer,
    String,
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
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=True, default=datetime.utcnow)

    user = relationship("User", back_populates="announcements")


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


