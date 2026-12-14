"""Load the AMCAT pilot briefing into the selected CampusSync database.

Run with DATABASE_URL set to the intended local database. Re-running this
script updates the same `amcat` program instead of adding a duplicate.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path


if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the intended test database before seeding AMCAT.")
if not os.environ["DATABASE_URL"].startswith("sqlite"):
    raise SystemExit("This AMCAT pilot seeder currently supports SQLite databases only.")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import database
from main import ExamProgramUpsert


DATA_FILE = PROJECT_ROOT / "data" / "amcat_pilot.json"


def seed() -> str:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    program_key = str(raw.pop("program_key", "")).strip().lower()
    if not program_key:
        raise ValueError("AMCAT pilot data must include a program_key")

    item = ExamProgramUpsert.model_validate(raw)
    database.Base.metadata.create_all(bind=database.engine)
    database.migrate_schema()
    db = database.SessionLocal()
    try:
        program = (
            db.query(database.ExamProgram)
            .filter(database.ExamProgram.program_key == program_key)
            .first()
        )
        values = item.model_dump()
        if program is None:
            db.add(database.ExamProgram(program_key=program_key, **values))
            action = "created"
        else:
            for field, value in values.items():
                setattr(program, field, value)
            program.updated_at = datetime.utcnow()
            action = "updated"
        db.commit()
        return action
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    result = seed()
    print(f"AMCAT exam information {result} in {database.SQLALCHEMY_DATABASE_URL}.")
