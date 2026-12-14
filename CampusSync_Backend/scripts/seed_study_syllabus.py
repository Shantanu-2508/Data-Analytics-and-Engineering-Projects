"""Upsert the structured syllabus catalog into the database selected by DATABASE_URL."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the intended database before seeding the syllabus.")
if not os.environ["DATABASE_URL"].startswith("sqlite"):
    raise SystemExit("This syllabus pilot seeder currently supports SQLite databases only.")
sys.path.insert(0, str(PROJECT_ROOT))

import database
from study_syllabus_api import StudySyllabusPayload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "catalog",
        nargs="?",
        type=Path,
        default=Path("data/fybtech_syllabus_2026_27.json"),
        help="Structured syllabus catalog JSON",
    )
    args = parser.parse_args()
    if not args.catalog.is_file():
        parser.error(f"Catalog not found: {args.catalog}")

    source = json.loads(args.catalog.read_text(encoding="utf-8"))
    payload = StudySyllabusPayload.model_validate(source)
    values = payload.model_dump()
    values["courses"] = [course.model_dump() for course in payload.courses]
    values["program_outcomes"] = [
        outcome.model_dump() for outcome in payload.program_outcomes
    ]

    database.Base.metadata.create_all(bind=database.engine)
    database.migrate_schema()
    db = database.SessionLocal()
    try:
        row = (
            db.query(database.StudySyllabus)
            .filter(database.StudySyllabus.academic_year == payload.academic_year)
            .first()
        )
        if row is None:
            row = database.StudySyllabus(**values)
            db.add(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
        db.commit()
        print(
            f"Published {payload.course_count} courses "
            f"({payload.detailed_course_count} with detailed syllabus) "
            f"for {payload.academic_year}."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
