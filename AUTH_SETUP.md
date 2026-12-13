# CampusSync backend setup

The API uses SQLite, salted PBKDF2 password hashes, and signed bearer tokens.
Set the following environment variables before starting the backend:

- `CAMPUSSYNC_TOKEN_SECRET`: a randomly generated secret with at least 32 bytes.
- `CAMPUSSYNC_ALLOWED_ORIGINS`: comma-separated browser origins allowed to call the API. Leave empty when the page is served from this same origin.
- `DATABASE_URL`: optional SQLAlchemy URL; defaults to `sqlite:///./campussync.db`.

The Docker image sets `DATABASE_URL=sqlite:////data/campussync.db` and declares
`/data` as a volume. Mount a persistent volume at `/data`; the local database
and CSV files are excluded from the image build context. The container runs as
UID 10001 and listens on port 8000. The API also serves the page at `/`, the
bridge at `/api.js`, and the app shell at `/app-shell.css` and `/app-shell.js`,
so the default frontend API base is same-origin. For local development, open
`http://127.0.0.1:8000/`; opening `CampusSync_.html` directly from disk prevents
browser sign-in from reaching the API.

Pass `CAMPUSSYNC_TOKEN_SECRET`, bootstrap credentials, and any allowed-origin
configuration at container runtime. Do not put secrets in the Dockerfile or
image. After the first startup creates the admin, remove the bootstrap password
from the runtime environment.

To bootstrap the first administrator, set both `CAMPUSSYNC_ADMIN_EMAIL` and
`CAMPUSSYNC_ADMIN_PASSWORD`. The email must end in `@vit.edu`; the password
must contain at least 12 characters. On startup, CampusSync creates that admin
only if no administrator exists. It does not change an existing account or
promote a non-admin account. Remove the bootstrap password from the environment
after the first successful startup.

On startup, the API applies additive SQLite schema upgrades. Existing task,
class, event, and announcement rows are retained. Legacy plaintext passwords
are converted to salted hashes and the old `password` values are cleared in
the same database transaction. Back up the database before deploying an
upgrade. The migration function is not run merely by importing `database.py`.

Public registration supports `Student` and `Faculty / CR` only. Admin accounts
must be created through the bootstrap environment variables. Authenticated
requests use an `Authorization: Bearer <access_token>` header; tokens expire
after 30 days. The browser remembers a successful login on that device until
the user logs out, clears browser storage, or the token expires.

Admin CSV imports never accept passwords. Imported accounts are blocked from
login until they exchange their one-time setup token at
`POST /api/account/complete-setup` for a password of at least eight characters.
See [CAMPUS_CSV_FORMAT.md](CAMPUS_CSV_FORMAT.md) for the accepted schemas and
CLI workflow. See [TIMETABLE.md](TIMETABLE.md) for the recurring class timetable
parser, importer, and API.
