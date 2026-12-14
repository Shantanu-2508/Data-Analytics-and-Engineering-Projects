"""Idempotently load the CyberCell VIT announcement pilot into a local SQLite DB.

Set DATABASE_URL to the intended test database before running this script. It
does not run automatically on application startup.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the test database before seeding this announcement.")
if not os.environ["DATABASE_URL"].startswith("sqlite"):
    raise SystemExit("This pilot seeder currently supports SQLite databases only.")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import database
from main import AnnouncementCreate


SOURCE_FILE = PROJECT_ROOT / "data" / "pilot_announcement_cybercell.json"


def main() -> None:
    payload = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    posted_by = payload.pop("posted_by")
    notice = AnnouncementCreate.model_validate(payload)

    database.Base.metadata.create_all(bind=database.engine)
    database.migrate_schema()

    values = notice.model_dump()
    values["registration_url"] = str(notice.registration_url) if notice.registration_url else None
    values["event_start_at"] = notice.event_start_at.isoformat() if notice.event_start_at else None
    values["event_end_at"] = notice.event_end_at.isoformat() if notice.event_end_at else None
    values["details"] = [section.model_dump() for section in notice.details]

    with database.SessionLocal() as session:
        announcement = (
            session.query(database.Announcement)
            .filter(
                database.Announcement.title == notice.title,
                database.Announcement.source_channel == notice.source_channel,
            )
            .first()
        )
        inserted = announcement is None
        if inserted:
            announcement = database.Announcement(
                posted_by=posted_by,
                user_id=None,
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            session.add(announcement)
        announcement.posted_by = posted_by
        for key, value in values.items():
            setattr(announcement, key, value)
        session.commit()
        session.refresh(announcement)
        action = "inserted" if inserted else "updated"
        print(f"{action} announcement id={announcement.id}: {announcement.title}")


if __name__ == "__main__":
    main()
