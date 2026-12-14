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

Admins can also upload a PDF through:

```http
POST /api/admin/timetable/import?replace=false
Authorization: Bearer <admin token>
Content-Type: multipart/form-data
file=@timetables/CSDS-C.pdf
```

The response contains `inserted`, `updated`, `skipped`, `total`, and the
affected `groups`.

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
