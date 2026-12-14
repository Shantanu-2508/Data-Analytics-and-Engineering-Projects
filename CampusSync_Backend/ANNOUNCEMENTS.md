# Announcements

Announcements can keep the source and publication details while presenting the
important information as a CampusSync card. The existing `message` field stays
as a plain-text summary, so older announcement records and CSV imports remain
valid.

Structured fields include a title, category, organizer, audience, source
channel/reference/date, event label and time window, mode, registration URL,
contact details, and up to 12 heading/intro/bullet sections. The UI renders
these fields as text and only turns an HTTPS registration URL into a link.

## Source workflow

For the pilot, WhatsApp, email, and PDF content is transcribed into the same
structured record. `source_channel` records where the notice came from, while
`source_reference` can hold a message label, email subject, or PDF title. This
does not connect to WhatsApp or email and does not perform OCR on PDFs; source
content must be reviewed before it is saved.

The sample CyberCell VIT recruitment notice is in
`data/pilot_announcement_cybercell.json`. To load or refresh it in a local test
database, run this from the repository directory in PowerShell:

```powershell
$env:DATABASE_URL = 'sqlite:///./campussync_login_test.db'
.\.venv\Scripts\python.exe .\scripts\seed_announcement_pilot.py
```

The script is idempotent for the sample title and source channel. It does not
run when the API starts.

## API

- `GET /api/announcements` returns the user's authenticated notice feed.
- `POST /api/announcements` accepts the same structured fields. Posting is
  limited to Faculty / CR and Admin accounts.
- Existing callers may continue sending only `{ "message": "..." }`.

The source publication date is separate from `created_at`, which tracks when
CampusSync received the record. Event times must include a timezone offset;
browser entry uses the device's local timezone and converts it to ISO 8601.
