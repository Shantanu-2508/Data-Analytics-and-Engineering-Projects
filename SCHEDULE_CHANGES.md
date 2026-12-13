# Dated timetable changes

CampusSync stores dated changes in `schedule_changes`, independently from the
recurring `timetable_entries` feed and the general announcements feed. This
keeps a one-day cancellation or room update from rewriting the normal weekly
schedule.

## Publish from the app

Sign in with an Admin account, open **More → Forum**, and use **Publish a dated
schedule change**. Enter the confirmed headline, details, date range, and
source. Leave cohort fields blank only when the update applies broadly. Fill in
branch, division, batch, or language group to narrow its audience. For a
campus-wide update, enter the campus name and leave cohort fields blank.

The UI does not create or prefill sample updates. Admins should transcribe
verified information from the source message, email, or PDF. Unpublishing is a
soft deactivation: it removes the notice from student results while retaining
its provenance in the database.

## Student view

Open **Timetable**. The **Schedule changes** panel shows active notices that
overlap the next seven local calendar days and match the selected cohort. A
notice may apply to a broader audience (for example, all divisions in a branch)
or to an exact cohort. Unspecified target dimensions are treated as broad;
notices targeted to a dimension the student has not selected are not shown.
The recurring timetable remains visible in its own section below.

Reminder Ranger checks the saved cohort’s weekly schedule and date-specific
changes before raising an alert. It applies a room, time, or online update to a
single matching class, removes a cancelled class, and pauses regular reminders
for holidays or special schedules. Ambiguous class matches are held back from
reminders until an admin clarifies the target. Reminders still require the app
to be open; browser notifications are optional and require explicit permission.

## API

All endpoints require a bearer token. The read route is available to signed-in
users; create, list, and deactivate routes require the Admin role.

```http
GET /api/timetable/changes?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&branch=CSDS&division=C
```

Optional filters are `campus`, `academic_year`, `term`, `lab_batch`, and
`language_group`. The requested range can span at most 90 days. Only active
records overlapping the date range and matching every supplied cohort
dimension are returned.

```http
GET /api/admin/schedule-changes?include_inactive=false&limit=100
POST /api/admin/schedule-changes
DELETE /api/admin/schedule-changes/{id}
```

`POST` accepts a JSON record with `title`, `message`, `change_type`, and
`effective_from`. `effective_to` defaults to the same day. Supported types:
`Cancellation`, `RoomChange`, `TimeChange`, `OnlineSession`, `Holiday`, and
`SpecialSchedule`. Source channels are `WhatsApp`, `Email`, `PDF`, and `Manual`.
Room changes require the new `room`; time changes require valid `start_time`
and `end_time`; online sessions require `mode`. Class-specific changes require
either a `subject` or `subject_code`, plus at least one class selector:
`slot_type`, `old_start_time`, or `old_room`. This keeps class-specific updates
from silently targeting multiple periods. Times use 24-hour `HH:MM` format.

Target fields: `campus`, `academic_year`, `term`, `branch`, `division`,
`lab_batch`, and `language_group`. Class details: `subject`, `subject_code`,
`slot_type`, `old_start_time`, `start_time`, `end_time`, `old_room`, `room`,
and `mode`. `source_channel`, `source_reference`, and
`source_published_at` preserve where and when the notice came from. Creator
identity is not exposed by student reads.

The database table is created by the existing SQLAlchemy `create_all` startup
step. No recurring timetable rows are changed by publishing or unpublishing a
notice.
