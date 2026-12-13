# CampusSync

CampusSync is a FastAPI + SQLite app with a multi-page student frontend for
tasks, events, announcements, and cohort timetables. It also includes admin-only
CSV and timetable import tooling.

## Project layout

| Path | Purpose |
|---|---|
| `main.py` | FastAPI app, authentication, CRUD routes, admin bootstrap |
| `database.py` | SQLAlchemy models and additive SQLite migrations |
| `timetable_data.py` | Timetable model, validation, import, and cohort queries |
| `timetable_api.py` | Authenticated timetable read/import routes |
| `schedule_changes_api.py` | Cohort-targeted, dated schedule change routes |
| `parse_timetable.py` | FF957 timetable PDF parser |
| `scripts/import_timetable.py` | Dry-run-first timetable CLI importer |
| `campussync_csv.py` | CSV validation and ingestion |
| `scripts/import_campus_csv.py` | CSV CLI importer |
| `CampusSync_.html` | Frontend entry, landing page, and sign-in shell |
| `api.js` | Frontend API bridge and dashboard logic |
| `app-shell.js` | Multi-page app routes and local study/reminder helpers |
| `app-shell.css` | Responsive CampusSync app styling |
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

Open <http://127.0.0.1:8000/>. The sign-in dialog opens on the first visit;
after signing in, CampusSync remembers the account on that device until logout
or the 30-day token expires. Registration accepts `Student` and `Faculty / CR`
accounts. See [AUTH_SETUP.md](AUTH_SETUP.md) for deployment, security, and Docker
details.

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

The app includes separate Today, Timetable, Tasks, Campus Events, Community,
Study Planner, Study Materials, and Preferences pages. The Study Materials
catalog starts with the FY B.Tech. 2026-27 syllabus pilot; nine language and
induction entries are structure-only because the supplied PDF has no detailed
pages for them. See STUDY_MATERIALS.md for its import steps and API contract.
Bro Connect compares imported cohort schedules and can print the shared times.
Teacher search uses imported timetable entries. The study planner saves
per-account blocks locally and can suggest a free time around imported classes.
Class reminders default to five minutes before class and can show an in-app
alarm with sound while the CampusSync tab is in the foreground. Browser
notifications are optional; background push is not configured.

Dated schedule changes have a separate database model, an admin publishing
flow, and a cohort-filtered panel on the Timetable page. See
[SCHEDULE_CHANGES.md](SCHEDULE_CHANGES.md) for the publisher workflow and API.
No schedule change has been seeded; an admin should publish a verified source
notice before the feature can be checked against real data.

Admins can now review a timetable PDF preview before importing it. The preview
is short-lived, tied to that exact file, and the import is recorded in an
Admin-only history. See [TIMETABLE.md](TIMETABLE.md) for the two-step API and
replacement behavior.

The room finder, forum, and exam-seat pages explain which verified feeds or
backend support are still needed. See [tasks/todo.md](tasks/todo.md) for the
feature-by-feature status and [AUTH_SETUP.md](AUTH_SETUP.md) for local launch
requirements. Open the app through `http://127.0.0.1:8000/`; opening the HTML
file directly from disk does not support API sign-in.
