# CampusSync

CampusSync is a FastAPI + SQLite backend with a single-page frontend for
student tasks, classes, events, announcements, and cohort timetables. It also
includes admin-only CSV and timetable import tooling.

## Project layout

| Path | Purpose |
|---|---|
| `main.py` | FastAPI app, authentication, CRUD routes, admin bootstrap |
| `database.py` | SQLAlchemy models and additive SQLite migrations |
| `timetable_data.py` | Timetable model, validation, import, and cohort queries |
| `timetable_api.py` | Authenticated timetable read/import routes |
| `parse_timetable.py` | FF957 timetable PDF parser |
| `scripts/import_timetable.py` | Dry-run-first timetable CLI importer |
| `campussync_csv.py` | CSV validation and ingestion |
| `scripts/import_campus_csv.py` | CSV CLI importer |
| `CampusSync_.html` | Single-page frontend |
| `api.js` | Frontend API bridge and dashboard logic |
| `tests/` | `unittest` suite for the timetable parser and importer |
| `timetables/` | Source timetable PDFs |
| `tasks/` | Feature plan and task checklist |

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirement.txt

$env:CAMPUSSYNC_TOKEN_SECRET = "replace-with-a-random-32-byte-secret"
# Optional first administrator:
$env:CAMPUSSYNC_ADMIN_EMAIL = "admin@vit.edu"
$env:CAMPUSSYNC_ADMIN_PASSWORD = "at-least-12-characters"

python -m uvicorn main:app --reload
```

Open <http://127.0.0.1:8000/>. Registration accepts `Student` and
`Faculty / CR` accounts. See [AUTH_SETUP.md](AUTH_SETUP.md) for deployment,
security, and Docker details.

## Timetable data

The repository currently includes the `CSDS-C` timetable source. Start the API
once to create the `timetable_entries` table, then import with the CLI or the
admin upload route:

```powershell
# Validate without writing
python scripts/import_timetable.py timetables/CSDS-C.pdf

# Commit
python scripts/import_timetable.py timetables/CSDS-C.pdf --apply
```

Students choose their cohort in the dashboard and see today's classes, the
current/next lecture, or the full week. See [TIMETABLE.md](TIMETABLE.md) for the
parser contract, API parameters, source provenance, and replace/upsert
semantics.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The suite parses the bundled PDF, checks resolved subjects/faculty/rooms and
lab batches, verifies idempotent and replace imports, checks in-place updates,
and rejects invalid records.

## Status and next work

Phase 1 of [tasks/plan.md](tasks/plan.md) (timetable foundation) is implemented.
`tasks/todo.md` tracks the remaining phases: schedule notices, admin
publishing, teacher/room lookup, Bro Connect, reminders, study planner, forum,
exam seats, leaderboard/survey, and PWA/settings work. Features that need data
the repository does not contain stay visibly marked as planned rather than
showing inferred results.
