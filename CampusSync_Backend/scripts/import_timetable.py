#!/usr/bin/env python
"""Validate and import an FF957 timetable PDF/JSON. Writes require --apply."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

import database  # noqa: E402
import timetable_data  # noqa: E402
from parse_timetable import TimetableParseError  # noqa: E402
from timetable_data import TimetableImportError, import_timetable_file  # noqa: E402


REQUIRED_COLUMNS = {
    "academic_year",
    "term",
    "campus",
    "branch",
    "division",
    "lab_batch",
    "language_group",
    "day_of_week",
    "start_time",
    "end_time",
    "subject",
    "subject_code",
    "faculty",
    "room",
    "slot_type",
    "source_file",
    "source_hash",
    "imported_at",
}


def ensure_schema() -> None:
    inspector = inspect(database.engine)
    if timetable_data.TimetableEntry.__tablename__ not in inspector.get_table_names():
        raise RuntimeError(
            "The timetable_entries table is missing; start the API once to initialize the schema"
        )
    columns = {
        column["name"]
        for column in inspector.get_columns(timetable_data.TimetableEntry.__tablename__)
    }
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise RuntimeError(
            "The timetable schema is incomplete (missing: "
            + ", ".join(sorted(missing))
            + "); start the API once to migrate it"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Import one CampusSync timetable source")
    parser.add_argument("source", type=Path, help="FF957 PDF or parsed JSON file")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="commit validated rows (without this flag, the command is read-only)",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="delete existing rows for the same year/term/branch/division before upserting",
    )
    args = parser.parse_args()

    if not args.source.is_file():
        parser.error(f"File does not exist: {args.source}")

    db = database.SessionLocal()
    try:
        ensure_schema()
        result = import_timetable_file(
            db,
            args.source,
            apply=args.apply,
            replace=args.replace,
        )

        if args.apply:
            db.commit()
            print(
                json.dumps(
                    {"mode": "applied", "source": str(args.source.resolve()), **result},
                    indent=2,
                )
            )
        else:
            db.rollback()
            print(
                json.dumps(
                    {
                        "mode": "dry-run",
                        "source": str(args.source.resolve()),
                        "would_insert": result["inserted"],
                        "would_update": result["updated"],
                        "would_skip": result["skipped"],
                        "groups": result["groups"],
                    },
                    indent=2,
                )
            )
            print("No rows were written. Pass --apply to commit this import.")
        return 0
    except (
        TimetableImportError,
        TimetableParseError,
        OSError,
        RuntimeError,
        SQLAlchemyError,
    ) as exc:
        db.rollback()
        print(f"Import failed: {exc}", file=sys.stderr)
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
