# Timetable data

CampusSync keeps recurring timetable data in its own `timetable_entries`
table. It is intentionally separate from `classes` (dated personal classes,
assignments, exams, and events) so importing a timetable never changes existing
schedule rows.

## Supported source

`parse_timetable.py` supports the VIT **FF957** PDF layout:

- page 1: division header, day rows, slot columns, subject/faculty/room cells;
- later pages: the course and faculty legend.

The parser refuses ambiguous files instead of silently importing partial data.
It resolves full subject titles, faculty names, rooms, end times, batches, and
the academic year/term from the PDF.

Current limitation: only the supplied `timetables/CSDS-C.pdf` source is in the
repository, and the PDF does not contain campus or language-group values. Those
columns stay empty until an authoritative source provides them.

## Parse to JSON

```powershell
python parse_timetable.py --output parsed_classes.json
# or explicit sources
python parse_timetable.py timetables/CSDS-C.pdf --output build/csds-c.json
```

The command does not depend on the process working directory; relative source
paths are resolved by the caller and the default output sits next to
`parse_timetable.py`.

## Import into the database

Start the API once so `create_all` creates/migrates `timetable_entries`, then:

```powershell
# read-only validation
python scripts/import_timetable.py timetables/CSDS-C.pdf

# commit
python scripts/import_timetable.py timetables/CSDS-C.pdf --apply

# replace the same academic year/term/branch/division before inserting
python scripts/import_timetable.py timetables/CSDS-C.pdf --apply --replace
```

The importer validates every record, records the source filename/hash/import
time, and is idempotent: importing the same PDF twice updates rows instead of
creating duplicates. A row is matched by academic year, term, branch, division,
day, start time, subject/code, lab batch, and language group, so room, faculty,
end time, and slot type changes are applied in place. Use `--replace` when the
source may have removed rows for a cohort.

Admins can upload a PDF through **More → Forum → Review and import a timetable PDF**.
The Admin interface and API both require a successful preview before an import
can be committed. The preview is bound to the uploaded filename and SHA-256,
expires after 20 minutes, and can be used once. The PDF is parsed in memory; the
source file is not saved or served by a public route. Unsupported layouts,
non-PDF content, and files larger than 20 MB are rejected.

The two-step API is:

```http
POST /api/admin/timetable/import/preview?replace=false
Authorization: Bearer <admin token>
Content-Type: multipart/form-data
file=@timetables/CSDS-C.pdf
```

The preview response includes `preview_id`, source filename/hash, insert/update/
skip counts, affected cohorts, up to 20 parsed sample rows, replacement count,
and the preview expiry. Review the records, then upload the **same PDF** with
the returned preview token:

```http
POST /api/admin/timetable/import?preview_id=<preview_id>
Authorization: Bearer <admin token>
Content-Type: multipart/form-data
file=@timetables/CSDS-C.pdf
```

Replacement is selected during preview and cannot be changed during apply.
Without a valid, unused preview token, the commit route rejects the import.
Every successful import stores an Admin-only audit record with source filename,
hash, academic year/term (when singular), cohort groups, import time, and row
counts. Admins can read the latest records from
`GET /api/admin/timetable/imports?limit=20` or the same page in CampusSync.

## API

Both endpoints require authentication.

`GET /api/timetable/groups` returns every imported cohort dimension:

```json
[
  {
    "academic_year": "2026-27",
    "term": "1",
    "campus": null,
    "branch": "CSDS",
    "division": "C",
    "lab_batch": null,
    "language_group": null,
    "classes": 15
  }
]
```

`GET /api/timetable` requires `branch` and `division`. Optional filters:
`academic_year`, `term`, `campus`, `lab_batch`, `language_group`, and
`day_of_week`. A selected lab batch returns lectures plus that batch's labs.

`GET /api/timetable/teachers?q=<text>&limit=30&offset=0` searches imported
faculty names, subject titles, and subject codes. Search text must contain at
least two characters. Results use the same timetable row schema and include
the cohort, period, and room fields needed by the teacher search page. Results
are authenticated and capped at 100 per request.

`GET /api/timetable/teachers/lookup` returns teacher profiles for the selected
cohort. It requires `q`, `branch`, `division`, `day_of_week`, and the browser's
local `current_time` (`HH:MM`). It accepts the same optional cohort dimensions
as `GET /api/timetable`. Each profile includes any in-progress periods, the
next four periods in the recurring week, subjects matching the search, and the
latest import time. Imports older than 60 days are marked stale. The lookup is
scoped to imported cohort schedules; it is not a campus-wide faculty directory.
Missing room and campus values remain empty in the API so the UI can label
them as unavailable instead of inferring a location. `current_status_unknown`
is true when a same-day period has no end time, so the UI avoids claiming the
teacher is free when the source cannot establish that.

```http
GET /api/timetable?branch=CSDS&division=C&lab_batch=B1&day_of_week=Monday
```

Each row includes subject/code, start/end time, faculty, room, slot type,
batch, language group, and the source filename/hash/import time.

An empty result is a normal `200 []`; invalid parameters return `422`. The
student UI only offers dimensions that exist in `/api/timetable/groups` and
stores the selected cohort in the browser (`localStorage`).

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover the PDF fixture (21 CSDS-C rows, resolved legend, batches,
rooms), idempotent/replace imports, cohort queries, and validation errors.
