#!/usr/bin/env python
"""Validate a CampusSync CSV; database writes require the explicit --apply flag."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

import database  # noqa: E402
from campussync_csv import (  # noqa: E402
    CSV_HEADERS,
    MAX_CSV_BYTES,
    CsvImportError,
    ingest_rows,
    parse_csv,
)


def ensure_migrated_schema(dataset: str) -> None:
    inspector = inspect(database.engine)
    required_tables = {"users", "classes", "tasks", "events", "announcements"}
    if not required_tables.issubset(set(inspector.get_table_names())):
        raise RuntimeError("Database tables are missing; start the API once to initialize the schema")

    required_user_columns = {
        "password_hash",
        "is_active",
        "must_reset_password",
        "password_setup_token_hash",
        "password_setup_expires_at",
    }
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if not required_user_columns.issubset(user_columns):
        raise RuntimeError("Database schema is not migrated; start the API once before importing CSV files")

    model_by_dataset = {
        "users": database.User,
        "classes": database.ClassSchedule,
        "tasks": database.Task,
        "events": database.Event,
        "announcements": database.Announcement,
    }
    model = model_by_dataset[dataset]
    table_columns = {column["name"] for column in inspector.get_columns(model.__tablename__)}
    needed = {column.name for column in model.__table__.columns}
    if not needed.issubset(table_columns):
        raise RuntimeError(f"Database schema for '{dataset}' is not migrated; start the API once first")


def main() -> int:
    parser = argparse.ArgumentParser(description="Import one CampusSync CSV dataset")
    parser.add_argument("dataset", choices=tuple(CSV_HEADERS))
    parser.add_argument("csv_file", type=Path)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="commit validated rows (without this flag, the command is read-only)",
    )
    args = parser.parse_args()

    if not args.csv_file.is_file():
        parser.error(f"CSV file does not exist: {args.csv_file}")
    if args.csv_file.stat().st_size > MAX_CSV_BYTES:
        parser.error(f"CSV exceeds the {MAX_CSV_BYTES // (1024 * 1024)} MB limit")

    db = database.SessionLocal()
    try:
        ensure_migrated_schema(args.dataset)
        rows = parse_csv(args.dataset, args.csv_file.read_bytes())
        result = ingest_rows(db, args.dataset, rows, apply=args.apply)
        if args.apply:
            db.commit()
            print(json.dumps({"mode": "applied", "dataset": args.dataset, **result}, indent=2))
            if result["setup_tokens"]:
                print("Store these one-time account setup tokens securely; they expire after 24 hours.")
        else:
            db.rollback()
            print(
                json.dumps(
                    {
                        "mode": "dry-run",
                        "dataset": args.dataset,
                        "would_insert": result["inserted"],
                        "would_skip": result["skipped"],
                    },
                    indent=2,
                )
            )
            print("No rows were written. Pass --apply to commit this import.")
        return 0
    except (CsvImportError, OSError, RuntimeError, SQLAlchemyError) as exc:
        db.rollback()
        print(f"Import failed: {exc}", file=sys.stderr)
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
