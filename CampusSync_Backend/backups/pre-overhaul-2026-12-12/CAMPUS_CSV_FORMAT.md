# CampusSync CSV imports

CampusSync accepts UTF-8 CSV files (with or without a UTF-8 BOM), up to 10 MiB
and 50,000 non-empty data rows. Header names must match the schema for the
selected dataset exactly; header order may vary. Extra or missing headers,
duplicate headers, malformed rows, and invalid dates/times reject the whole
upload. Dates use `YYYY-MM-DD`; times use 24-hour `HH:MM`.

Optional values may be empty. The header itself must still be present.

| Dataset | Exact headers | Required values and defaults |
|---|---|---|
| `users` | `name,email,role,prn` | Name and `@vit.edu` email required. Role is `Student` or `Faculty / CR`. Student PRN is 6–15 digits. Faculty/CR PRN is ignored. Admins cannot be imported. No password column is accepted. |
| `classes` | `name,day_of_week,time,room,item_type,item_date` | Name required. `item_type` defaults to `Class` and may be `Class`, `Assignment`, `Exam`, or `Event`. Imported rows are global campus schedule rows. |
| `tasks` | `email,name,due_date,priority,task_type,reminder_offset,is_done` | Owner email and name required; owner must already exist. Priority defaults to `Medium` (`High`, `Medium`, or `Low`). Type defaults to `Task` (`Task`, `Assignment`, `Exam`, `Reminder`, or `Note`). `is_done` accepts `true/false`, `yes/no`, or `1/0` and defaults to false. |
| `events` | `name,club_name,time,event_date,duration_minutes,room` | Name required. Duration defaults to 60 minutes and must be 1–1440. Imported rows are global campus events. |
| `announcements` | `posted_by,message` | Both values required. These are historical/admin-imported announcements; new API announcements derive the poster from the authenticated account. |

Uploads are admin-only at `POST /api/admin/upload-csv?dataset=<dataset>` with
the CSV sent as multipart field `file` and an `Authorization: Bearer ...`
header. Each upload is one database transaction. Exact duplicate rows are
skipped, existing user email/PRN conflicts reject the upload, and no dataset
is truncated.

User imports create accounts that cannot log in until setup is completed.
The upload response includes a one-time setup token for each newly imported
account (or a refreshed token for an existing account still awaiting setup).
Tokens expire after 24 hours. Deliver these tokens to users through a secure
channel and do not store them in shared logs. Users set their own password with
`POST /api/account/complete-setup` using `{ "setup_token": "...", "password": "..." }`.

## Command line

The database schema must already be initialized by starting the API once.
The CLI does not run migrations. It validates against the configured database
and is read-only by default:

```powershell
python scripts/import_campus_csv.py classes path\to\classes.csv
```

To commit a validated dataset, add the explicit `--apply` flag:

```powershell
python scripts/import_campus_csv.py classes path\to\classes.csv --apply
```

For a users dataset, the applied command prints one-time setup tokens. Protect
the terminal output and transfer each token privately. Load users before tasks
that refer to those users by email.
