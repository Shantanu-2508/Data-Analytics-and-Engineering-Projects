# Exam information

Exam schedules are stored as structured rows and rendered as date, time,
course, venue, status, instructions, and source details. The Exam Schedule page
also has a separate AMCAT assessment section for a multi-day test window,
syllabus, requirements, test rules, start steps, and source notes.

## Shared schedule fields

- Exam title and type (`Mid-semester`, `End-semester`, `Quiz`, `Practical`,
  `Viva`, or `Other`)
- Optional course code/name, date, start/end time, venue, and instructions
- Status: `Scheduled`, `Rescheduled`, or `Cancelled`
- Optional scope: campus, branch, division, lab batch, language group,
  academic year, and term
- Source channel (`WhatsApp`, `Email`, `PDF`, or `Manual`), source reference,
  optional official URL, and publication date

Student-specific seat assignments are intentionally not part of the shared
schedule response. They need a separate verified identity-to-seat mapping.

## API

Both routes require a bearer token. Schedule writes are restricted to Admins.

- `GET /api/exams` returns general entries plus entries matching the supplied
  cohort query parameters (`campus`, `branch`, `division`, `lab_batch`,
  `language_group`, `academic_year`, `term`). If a parameter is omitted,
  entries scoped to that dimension are excluded.
- `PUT /api/admin/exams` creates or updates one row by `source_key`. Reuse the
  same stable key when refreshing a source row; concurrent duplicate keys are
  rejected by the database uniqueness constraint.
- `GET /api/exam-programs/amcat` returns the structured AMCAT briefing.
- `PUT /api/admin/exam-programs/amcat` creates or updates the AMCAT briefing.

## AMCAT pilot

The supplied syllabus/instructions PDF and Zoom meeting notes were transcribed
to `data/amcat_pilot.json`. The dates are 17–23 December 2026. The exact student
slot remains a lab-session assignment from the department. Unknown eligibility
and section-wise marks are explicitly called out; no student-specific seat or
login credentials are included. The note about Windows 8 pop-up settings
preserves the conflict between the two provided documents for faculty to
clarify.

Seed or refresh the `amcat` row in the local test database with:

```powershell
$env:DATABASE_URL = 'sqlite:///./campussync_login_test.db'
.\.venv\Scripts\python.exe .\scripts\seed_amcat_pilot.py
```

The seeder is idempotent and does not run on API startup. It creates the
structured table if needed, then updates the single record identified by
`program_key=amcat`.

Example admin payload (replace the values with details transcribed from an
official source):

```json
{
  "title": "Exam title from notice",
  "exam_type": "Mid-semester",
  "course_code": "COURSE-CODE",
  "course_name": "Course name",
  "exam_date": "YYYY-MM-DD",
  "start_time": "09:00",
  "end_time": "10:30",
  "venue": "Room from official notice",
  "instructions": "Reporting time and other instructions",
  "status": "Scheduled",
  "campus": "Kondhwa Campus",
  "branch": "CSDS",
  "division": "C",
  "academic_year": "2026-27",
  "term": "1",
  "source_key": "unique-key-for-this-exam-row",
  "source_channel": "PDF",
  "source_reference": "Official notice title or message date",
  "source_url": null,
  "source_published_at": null
}
```

The exam table is created with the existing startup schema initialization. No
seat numbers, PRNs, phone numbers, or other student identifiers are returned
by the shared exam endpoint.
