# CampusSync Feature Integration

## Phase 1: Timetable foundation

- [x] Task 1: Make source parsing installable and reproducible.
- [x] Task 2: Persist timetable data with a safe importer.
- [x] Task 3: Add cohort filters and timetable API contracts.
- [x] Task 4: Build the student timetable experience.

## Checkpoint: Timetable foundation

- [x] Import supplied schedules without duplicates and preserve source provenance.
- [x] Show supported cohorts through the authenticated API and student UI.
- [x] Keep unsupported cohorts unavailable rather than showing fabricated data.

## Phase 2: Changes, notices, and campus lookup

- [ ] Task 5: Add dated schedule changes and campus notices (separate schema, Admin publishing/deactivation, and cohort/date-filtered student view implemented; awaiting a verified sample notice for source-based verification).
- [ ] Task 6: Add controlled admin data publishing (timetable PDF preview/apply, per-admin single-use expiring preview token, size/signature checks, and import audit history implemented; notice source-file parsing remains open).
- [ ] Task 7: Add teacher lookup (cohort-scoped teacher profiles, in-progress class, next four periods, room/campus gaps, and stale-import messaging implemented; needs comparison with additional supplied schedule sources).
- [ ] Task 8: Add empty-room lookup.

## Checkpoint: Reliable campus data

- [ ] Validate schedule overrides, teacher/room results, and admin publishing against source files.

## Phase 3: Personal productivity

- [ ] Task 9: Add Bro Connect (up to 30 participants, common and majority availability, and browser-local print/PDF implemented; needs schedule comparison and PDF review).
- [ ] Task 10: Add lecture reminders.
- [ ] Task 11: Add the local study planner.

## Phase 4: Community and exam tools

- [ ] Task 12: Add the student forum.
- [ ] Task 13: Add exam information and seat lookup.
- [ ] Task 14: Add division leaderboard and account-unlinked survey (fixed-choice monthly pulse, account-unlinked response rows, raw opt-in participation tally, 20-response division threshold, 5-response answer-cell suppression, rounded aggregate counts, 90-day retention and same-browser withdrawal implemented; needs privacy/API verification and broader cohort data before the board can populate).

## Phase 5: Settings and product finish

- [ ] Task 15: Add settings and installable PWA support.
- [ ] Task 16: Complete supporting information and contribution flows.

## Current frontend progress (2026-12-13)

These items remain open until their full acceptance criteria are met:

- Teacher search now uses the saved cohort and shows its in-progress class,
  next four weekly periods, source import date, and explicit missing/stale-data
  messages. Results do not represent a campus-wide faculty directory; source
  coverage is limited to imported cohort schedules.
- Bro Connect compares up to 30 selected cohort schedules, reports common and
  majority-available windows, and prints locally from the browser. It still
  needs manual verification against overlapping schedules and a saved PDF.
- Reminder Ranger now defaults to a five-minute alert and supports per-class
  timing or opt-out, three selectable tones, preview, snooze, and optional
  browser notifications after permission. It refreshes the saved cohort's
  schedule plus today's dated changes before alerting, applies unambiguous
  room/time/online changes, removes cancelled classes, pauses regular alerts
  for holidays/special schedules, and avoids marking an unseen alert as sent
  when the tab is hidden without notification permission. Still open: testing
  on actual browsers/devices and background push after the app is closed.
- The local study planner saves topics per account and suggests a time around
  imported classes. It does not yet generate syllabus or exam-based plans.
- The Division board & survey uses an optional monthly fixed-choice poll. It
  ranks only divisions by raw browser-profile submissions (not participation
  rates, since verified division sizes are unavailable), stores no account
  identifier in response rows, rounds thresholded aggregates, suppresses small
  answer groups, and supports current-month withdrawal. It needs verification
  and at least two divisions with 20 submissions each before rankings appear.
- Empty-room occupancy, forum threads/replies, and exam-seat lookup are
  interface placeholders until their source data and backend workflows exist.
- Campus events, tasks, announcements, and timetable reads use the existing
  authenticated API.
