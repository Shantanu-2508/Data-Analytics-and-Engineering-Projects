# Implementation Plan: CampusSync Feature Integration

## Overview

Build functional equivalents of the reusable features exposed by the VIT Timetable site inside CampusSync, using CampusSync branding and its existing FastAPI, SQLite, and login foundation. The implementation is phased so timetable data is reliable before features that depend on it are enabled.

This plan covers the timetable, notices and schedule changes, reminders, free-room and teacher lookup, timetable comparison, study planning, forum, exam-seat lookup, leaderboard/survey, settings, PWA installation, and supporting information pages. One-off ads and event-campaign content are not reusable features. The reference page also links to broader VITcore features that are outside this scope.

## Current State

- CampusSync has login, roles, tasks, dated classes/events, announcements, CSV imports, and SQLite additive migrations.
- The frontend now has separate Today, Timetable, Tasks, Events, Community, Study Planner, and Preferences pages, with additional entries for Bro Connect, teacher search, room finding, and exam-day information.
- The repository includes a timetable parser, one CSDS-C PDF, and parsed records for that cohort. This is not full-campus schedule or room-occupancy coverage.
- The existing class model cannot represent a recurring timetable with an end time, campus, section, lab batch, or language group.
- No authoritative timetable set for other sections, room inventory, instructor schedule, schedule-change feed, exam-seat map, or language-group map is in the repository yet. You have source PDFs/files available to supply for those phases.
- There is no AI provider configured. The study planner will start as a local, explainable schedule generator; no student data will be sent to an external AI service.
- The repository includes a README and timetable parser/importer tests.

The feature-by-feature current status is recorded in [todo.md](todo.md). Bro
Connect, local study planning, imported-schedule teacher search, and foreground
browser reminders have initial implementations. Room occupancy, a complete
faculty directory, forum services, background push, and exam-seat lookup still
need verified data or backend workflows.

## Reference Feature Inventory

| Feature family | Behavior to reproduce in CampusSync | Main prerequisite |
|---|---|---|
| Personal timetable | Choose branch, division, lab batch, and optional language group; show today's/weekly schedule and next class | Valid schedule data for each supported cohort |
| Schedule notices | Show campus, cohort, date, holiday, cancellation, room/time, online, and special-schedule changes | Dated, scoped schedule-change records and an admin publisher |
| Lecture reminders | Opt-in reminders with configurable timing/priority and browser push where supported | Accurate schedules, PWA service worker, push configuration |
| Empty classrooms | Find available rooms by campus, day, time window, and building | Room inventory plus schedules covering those rooms |
| Bro Connect | Compare 2–30 cohort schedules, find shared free slots, export a PDF | Cohort schedules; keep peer selections local to the browser |
| Find a teacher | Search by name/subject and show current room plus the next four periods | Verified faculty and room data |
| Forum | Create questions/updates, read posts, reply, report content | Authenticated API, rate limits, moderation and reporting flow |
| Study Planner | Generate daily/weekly study blocks around classes, exams, activities, and sleep | Exam dates and local scheduling rules; no AI provider is available |
| Exam seat lookup | Look up room/bench and display exam instructions | Authoritative seating files and a privacy decision for roll numbers |
| Engagement | Division leaderboard and account-unlinked feedback survey | Clear ranking/participation rules and privacy-conscious aggregation |
| Settings and install | Theme/style, time format, reminder preferences, accessible mobile install/offline shell | Preference storage, manifest, service worker |
| Supporting pages/data intake | About/resources/contact/privacy/terms and controlled timetable data submission | Maintained CampusSync content and admin-only import workflow |

## Architecture Decisions

- Keep recurring timetable entries separate from the existing dated classes, assignments, exams, and events.
- Normalize imported records to one schema with academic year/term, campus, branch, division, lab batch, language group, day, start/end, subject, faculty, room, and source provenance. Only filters supported by the supplied data will be shown.
- Keep schedule changes separate from recurring entries so a cancellation or room change does not rewrite the base timetable.
- Add imports as dry-run-first operations. Unsupported or ambiguous source layouts must be reported instead of silently producing partial schedules.
- Build new API and UI code in feature modules; keep existing auth and endpoints backward compatible. Do not grow the current main.py and single HTML page into one large feature bundle.
- Store cohort choice and Bro Connect peer selections in the browser initially. Do not add more student identifiers to storage.
- CampusSync currently stores student PRN values in its user database. Before implementing seat lookup, decide whether it can use that account value, must request it locally for each lookup, or should be excluded. Do not log roll numbers.
- Use a deterministic local study planner first. A remote AI provider can be added only after one is selected and data-sharing behavior is approved.
- Build equivalents in CampusSync's visual system rather than copying the reference site's branding, text, or exact layout.

## Implementation Phases

### Phase 1: Timetable foundation

#### Task 1: Make source parsing installable and reproducible

**Acceptance criteria:**
- [ ] Declare the PDF parsing dependency in the manifest used by local and Docker installs.
- [ ] Accept explicit input/output paths and validate parser output against the canonical fields.
- [ ] Report unsupported/ambiguous files clearly; do not depend on the process working directory.

**Verification:** Run the parser manually against each supplied timetable source and inspect record counts and representative entries. No automated test suite exists yet.

**Dependencies:** None.

**Files likely touched:** parse_timetable.py, requirement.txt.

**Estimated scope:** Small.

#### Task 2: Persist timetable data with a safe importer

**Acceptance criteria:**
- [ ] Add an additive timetable schema with cohort dimensions, time ranges, term, and source provenance.
- [ ] Add a dry-run/apply importer that validates records, reports skipped/invalid rows, and is idempotent.
- [ ] Existing task/class/event/announcement rows remain unchanged by the migration/import.

**Verification:** Use a disposable database for dry-run, apply, and repeat-import checks; inspect that all source records are represented once.

**Dependencies:** Task 1.

**Files likely touched:** database.py, scripts/import_timetable.py, a focused timetable data module.

**Estimated scope:** Medium.

#### Task 3: Add cohort filters and timetable API contracts

**Acceptance criteria:**
- [ ] Authenticated timetable requests require an available cohort filter and return typed, deterministic results.
- [ ] API responses preserve start/end time, cohort fields, faculty, room, type, and source freshness.
- [ ] Empty, invalid, and unsupported cohorts return clear, predictable responses.

**Verification:** Make authenticated requests for CSDS-C and an unsupported cohort and inspect response shape, sorting, and errors.

**Dependencies:** Task 2.

**Files likely touched:** timetable API module, main.py, API documentation.

**Estimated scope:** Small to medium.

#### Task 4: Build the student timetable experience

**Acceptance criteria:**
- [ ] A student selects their cohort and sees today's/weekly schedule, current time, and next class.
- [ ] Settings show only dimensions supported by imported data; selection survives refresh on that browser.
- [ ] Loading, error, empty, and TBA states are accessible and usable on mobile.

**Verification:** Use the browser at narrow and desktop widths; choose CSDS-C, refresh, and check empty/error behavior.

**Dependencies:** Task 3.

**Files likely touched:** CampusSync_.html, api.js, a timetable UI module and stylesheet.

**Estimated scope:** Medium.

### Checkpoint: Timetable foundation

- [ ] Supplied schedules import without duplicate records and with visible data provenance.
- [ ] A student can select a supported cohort and view its schedule from the API.
- [ ] Unsupported cohorts remain unavailable rather than showing fabricated data.

### Phase 2: Changes, notices, and campus lookup

#### Task 5: Add dated schedule changes and campus notices

**Acceptance criteria:**
- [ ] Represent cancellations, room/time changes, online sessions, holidays, and date-bounded special schedules separately from recurring classes.
- [ ] Target notices by campus/cohort/date and show only applicable, active notices.
- [ ] Preserve the existing announcement API while adding schedule-specific notice types.

**Verification:** Create sample changes for one cohort and date; confirm the base timetable is unchanged and only matching users see them.

**Dependencies:** Task 3.

**Files likely touched:** schedule-change model/module, notices API module, UI notice component, admin publishing interface.

**Estimated scope:** Medium.

#### Task 6: Add controlled admin data publishing

**Acceptance criteria:**
- [ ] Admins can validate and publish supplied schedule/notice source files, with a preview before commit.
- [ ] Store source filename, import time, term, and row counts; reject unsupported files and cap upload sizes.
- [ ] Private source files and roll-number lists are not exposed through public routes or logs.

**Verification:** Preview and publish a disposable sample file as admin; confirm student reads only normalized records and unauthorized roles cannot publish.

**Dependencies:** Tasks 1–3 and Task 5.

**Files likely touched:** import/admin API module, importer modules, admin UI module, documentation.

**Estimated scope:** Medium.

#### Task 7: Add teacher lookup

**Acceptance criteria:**
- [ ] Search faculty by name or subject using imported verified data.
- [ ] Show current room and the next four scheduled periods with campus and time.
- [ ] If faculty/room data is missing or stale, show that clearly instead of guessing.

**Verification:** Search known and unknown faculty against a supplied schedule; compare current/next periods with source data.

**Dependencies:** Tasks 2–3 and faculty/room source files.

**Files likely touched:** teacher API module, teacher UI module, timetable query module.

**Estimated scope:** Medium.

#### Task 8: Add empty-room lookup

**Acceptance criteria:**
- [ ] Filter free rooms by campus, date, time window, and building.
- [ ] Treat class intervals consistently at start/end boundaries and include only rooms in the verified inventory.
- [ ] Explain when data coverage is incomplete for a campus or time range.

**Verification:** Compare a few selected room/time windows with the imported schedule and inventory.

**Dependencies:** Tasks 2–3 and room inventory files.

**Files likely touched:** room availability API module, room finder UI module, timetable query module.

**Estimated scope:** Medium.

### Checkpoint: Reliable campus data

- [ ] Schedule changes do not corrupt the recurring timetable.
- [ ] Teacher and room tools show only results supported by the supplied source files.
- [ ] Admin data publishing is role-protected and auditable.

### Phase 3: Personal productivity

#### Task 9: Add Bro Connect

**Acceptance criteria:**
- [ ] Compare the user's schedule with one or more locally entered peer cohorts, up to 30 participants.
- [ ] Show common free slots and majority-available slots for groups.
- [ ] Export a PDF without uploading peer identities or schedules.

**Verification:** Compare sample schedules with overlapping and empty availability; generate and inspect a PDF.

**Dependencies:** Task 4 and cohort schedule coverage.

**Files likely touched:** Bro Connect UI module, availability module, PDF export module.

**Estimated scope:** Medium.

#### Task 10: Add lecture reminders

**Acceptance criteria:**
- [ ] Students can opt into reminders and configure timing and priority by class type.
- [ ] Reminders account for applicable schedule changes and avoid sending duplicates for the same lecture.
- [ ] Browser push is used only after explicit permission; an in-app reminder remains available when push is unsupported.

**Verification:** Check reminder timing for a normal lecture, changed room/time, cancellation, denied notification permission, and duplicate scheduling.

**Dependencies:** Tasks 4–5 and PWA service worker from Task 15.

**Files likely touched:** reminder model/API module, scheduler module, service worker, reminder settings UI.

**Estimated scope:** Medium.

#### Task 11: Add the study planner

**Acceptance criteria:**
- [ ] Generate editable daily and weekly study blocks around classes, user activities, sleep, and supplied exam dates.
- [ ] Explain why blocks were placed and allow students to regenerate or adjust them.
- [ ] Keep inputs and plans on-device for the first release; do not call an external AI service.

**Verification:** Generate a plan from a sample timetable, exam date, sleep window, and activity; inspect conflicts and edits.

**Dependencies:** Task 4 and exam date data.

**Files likely touched:** planner UI module, local scheduling module, study planner documentation.

**Estimated scope:** Medium.

### Phase 4: Community and exam tools

#### Task 12: Add the student forum

**Acceptance criteria:**
- [ ] Authenticated students can create posts/questions, browse by time/topic, and reply.
- [ ] Users can report content; admins can hide/remove reported content and rate limits prevent spam.
- [ ] Escape rendered user content and make moderation state visible to its author.

**Verification:** Exercise create/read/reply/report/moderate flows with student and admin accounts.

**Dependencies:** Existing auth plus a moderation policy.

**Files likely touched:** forum models/API module, forum UI module, admin moderation UI.

**Estimated scope:** Medium.

#### Task 13: Add exam information and seat lookup

**Acceptance criteria:**
- [ ] Show exam instructions and allow a student to query seat/room using authoritative imported data.
- [ ] Do not log roll numbers; lookup follows the approved privacy choice for the PRN already stored by CampusSync.
- [ ] Missing or ambiguous matches produce a clear result and source freshness is visible.

**Verification:** Check known, missing, and duplicate sample records using a disposable dataset.

**Dependencies:** Admin data publishing and the user decision about PRN handling; exam seating files.

**Files likely touched:** exam data/import module, exam API module, exam UI module, privacy documentation.

**Estimated scope:** Medium.

#### Task 14: Add division leaderboard and account-unlinked survey

**Privacy and metric decisions:** The board ranks divisions by voluntary
submissions to one fixed-choice monthly CampusSync priorities pulse. It does
not rank people, grades, or personal activity. A random browser-profile token
prevents repeat submissions from that profile in the month; only a month-scoped
one-way hash is stored, with no account ID, name, PRN, email, free-text answer,
or exact submission time. The selected branch/division, answer, and submission
date are stored for aggregation. Results require 20 responses per division,
answer categories below 5 are hidden, displayed counts are rounded to five, and
rankings appear only after two divisions meet the threshold. Participation is
optional and responses expire after 90 days; a student can withdraw the current
month’s response from the same browser profile. This is one response per
browser profile, not a guarantee of one response per person.

**Acceptance criteria:**
- [ ] Define and show a division leaderboard without exposing student names or PRNs.
- [ ] Collect survey answers without account identifiers and show an explicit anonymous-data explanation.
- [ ] Apply minimum group sizes before displaying aggregates.

**Verification:** Submit sample activity/survey data and confirm individual responses cannot be retrieved from public endpoints.

**Dependencies:** The monthly participation metric and 90-day retention policy are defined above; enough imported divisions are required before the board can populate.

**Files likely touched:** aggregate data module, leaderboard/survey API module, leaderboard/survey UI module, privacy documentation.

**Estimated scope:** Medium.

### Phase 5: Settings and product finish

#### Task 15: Add settings and installable PWA support

**Acceptance criteria:**
- [ ] Add accessible theme, clock format, reminder preference, and supported visual/haptic settings.
- [ ] Add a web manifest and service worker for installability and a useful offline shell.
- [ ] Keep settings on-device unless a setting must sync across devices.

**Verification:** Install on a supported browser, refresh offline, and check keyboard access, 12/24-hour display, and reduced-motion behavior.

**Dependencies:** Tasks 4 and 10.

**Files likely touched:** settings UI module, manifest, service worker, shared styles.

**Estimated scope:** Medium.

#### Task 16: Complete supporting information and contribution flows

**Acceptance criteria:**
- [ ] Provide CampusSync About, resources, contact, privacy, terms, and survey information pages.
- [ ] Let students submit schedule source files through a private, moderated intake; publication remains admin-controlled.
- [ ] Remove stale reference-site campaign copy and use CampusSync-owned content.

**Verification:** Check all links and forms, verify uploads remain private until approved, and review copy for current CampusSync behavior.

**Dependencies:** Task 6 and approved privacy/content policies.

**Files likely touched:** supporting pages/UI modules, upload intake module, documentation.

**Estimated scope:** Medium.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Only CSDS-C is currently parsed, and every room/faculty value is TBA. | Teacher and free-room features would be unreliable. | Gate those features on complete source data; do not infer missing values. |
| Source files may use different layouts and update cycles. | Parser errors could publish incomplete schedules. | Validate by source format, preview imports, keep provenance, and reject ambiguous input. |
| Exam seat lookup and current CampusSync PRN storage have different privacy expectations from the reference. | Unexpected student-data exposure. | Decide on PRN handling first, do not log the value, and document retention and access. |
| Reminders and forums create abuse/operational costs. | Spam, unwanted notifications, and moderation load. | Opt-in reminders, rate limits, reports, admin moderation, and staged rollout. |
| Study Planner is described as AI-powered but no provider is configured. | External AI would add cost and data-sharing. | Start with a local deterministic planner and keep plans on-device. |

## Open Questions

- Which cohorts should the initial timetable release cover? The current repository data covers only CSDS-C; you said more raw PDFs/files are available.
- Should cohort preferences remain browser-local, or sync to the signed-in account?
- For seat lookup, should the feature use the PRN already stored with an account, ask locally on each lookup, or wait until PRN storage policy changes?
- What source files are available for faculty/rooms, schedule changes, exam dates/seats, and language groups, and what formats are they?
- Is a deterministic local study planner acceptable until you choose an AI provider?

## Approval Checkpoint

Review this feature map and phases before implementation. The existing untracked parser, parsed JSON, and source PDF must remain intact. The first implementation slice is Tasks 1–4; later data-dependent features should only be enabled after their source files are supplied and validated.
