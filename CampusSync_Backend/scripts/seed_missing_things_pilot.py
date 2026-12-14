"""Idempotently load the two screenshot-based Lost & Found pilot reports.

Set DATABASE_URL to the intended local SQLite database before running. Contact
phone numbers from the source screenshots are intentionally not imported, and
the saved item photos are cropped above the message captions.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the test database before seeding these reports.")
if not os.environ["DATABASE_URL"].startswith("sqlite"):
    raise SystemExit("This pilot seeder currently supports SQLite databases only.")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import database


SOURCE_FILE = PROJECT_ROOT / "data" / "pilot_missing_things.json"
IMAGE_DIR = PROJECT_ROOT / "data" / "missing-things"


def main() -> None:
    records = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    database.Base.metadata.create_all(bind=database.engine)
    database.migrate_schema()
    with database.SessionLocal() as session:
        for data in records:
            filename = data["image_filename"]
            if Path(filename).name != filename or not (IMAGE_DIR / filename).is_file():
                raise SystemExit(f"Missing or invalid item image: {filename}")
            report = (
                session.query(database.MissingThing)
                .filter(database.MissingThing.source_reference == data["source_reference"])
                .first()
            )
            inserted = report is None
            if inserted:
                report = database.MissingThing(
                    status="Open",
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
                session.add(report)
            for key, value in data.items():
                if key != "reported_by":
                    setattr(report, key, value)
            report.reported_by = data["reported_by"]
            action = "inserted" if inserted else "updated"
            print(f"{action}: {data['item_name']}")
        session.commit()
    print(f"Loaded {len(records)} Lost & Found pilot reports.")


if __name__ == "__main__":
    main()
