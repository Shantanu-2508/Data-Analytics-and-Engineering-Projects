# Missing Things (Lost & Found)

The Missing Things board is a shared, authenticated Lost & Found feed. Reports
are stored as structured data and rendered as item cards rather than document
uploads.

## Report fields

- `item_type`: `Lost` or `Found`
- item name, optional category, and identifying description
- location, optional date and approximate time
- optional safe return instructions
- open/resolved status, reporter display name, and account ownership

Only signed-in users can read or post reports. A reporter or Admin can mark a
report resolved or reopen it. Contact instructions are visible to signed-in
users, so the interface asks reporters not to post personal email addresses,
phone numbers, or sensitive ID details. Ownership is checked by the API; user
IDs and email addresses are not included in the public response.

## API

- `GET /api/missing-things?status=Open&item_type=All&q=...&limit=30&offset=0`
- `POST /api/missing-things`
- `PATCH /api/missing-things/{id}/status` with `{ "status": "Resolved" }`

The database creates the `missing_things` table on startup. Two screenshot-based
pilot reports are recorded in `data/pilot_missing_things.json`; their photos
are cropped to the item only in `data/missing-things/`. The phone numbers from
the WhatsApp captions are not stored. To load or refresh these records in the
local test database, run this from the repository directory in PowerShell:

```powershell
$env:DATABASE_URL = 'sqlite:///./campussync_login_test.db'
.\.venv\Scripts\python.exe .\scripts\seed_missing_things_pilot.py
```

The script is idempotent by source reference and does not run at API startup.
The original Wednesday wording is kept as an approximate time note; no exact
calendar date is inferred. Location and identifying details should be reviewed
before posting to a wider campus audience.
