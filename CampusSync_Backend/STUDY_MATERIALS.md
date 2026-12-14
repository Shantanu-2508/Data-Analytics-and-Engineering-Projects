# Study materials

CampusSync's Study Materials page starts with a course-oriented syllabus
catalog. The first pilot is the supplied FY B.Tech. DESH A.Y. 2026-27
syllabus. Course structure, weekly hours, credits, course sections, practical
work, reading lists, program outcomes, and original PDF page references are
stored as structured data and shown inside the app.

## Pilot coverage

- 25 course entries from the course structure on page 4
- 16 entries with detailed syllabus pages
- 9 structure-only entries: language variants and Induction Training
- 11 program outcomes

The nine structure-only entries show their code, name, semester, credits, and
weekly hours. Their missing syllabus is labelled as absent from the supplied
PDF. No syllabus text is inferred for them.

The source lists four language variants for each semester. CampusSync displays
those variants as options; a student's selected language is not inferred from
this general syllabus.

## Rebuild and seed the pilot

Run these commands from the project directory in PowerShell:

    .\.venv\Scripts\python.exe .\scripts\extract_fybtech_syllabus.py "C:\Users\shant\Downloads\FYBTech_Syllabus_A.Y2026-27-Revision_0.pdf"
    $env:DATABASE_URL = 'sqlite:///./campussync_login_test.db'
    .\.venv\Scripts\python.exe .\scripts\seed_study_syllabus.py

The extractor writes data/fybtech_syllabus_2026_27.json. The seeder upserts
one catalog per academic year in the selected SQLite database. It does not run
at API startup.

## API

Both routes require bearer-token authentication. Publishing is Admin-only.

- GET /api/study-syllabi/{academic_year} returns the course catalog and
  program outcomes for that year.
- PUT /api/admin/study-syllabi/{academic_year} validates and upserts an
  entire catalog for that year. The year in the body must match the URL, course
  codes must be unique, and the published counts must match the course list.

The student page is #app/materials. Search covers course names, codes, and
syllabus topics. Semester and source module/common filters narrow the course
navigator. Selecting a course opens a focused detail pane with separate tabs
for overview, syllabus, practicals and assignments, notes, and the reading
list. Source sections keep their original order and PDF page references.

The selected course and tab are reflected in the page hash, so a course section
can be bookmarked or shared. Notes and other uploads are not present yet; their
tab explains that the current source has not supplied them, without showing
sample or invented files.

Lecture notes and separate class-code materials are not in this pilot PDF.
They can be added as distinct resource types after their source files are
provided.
