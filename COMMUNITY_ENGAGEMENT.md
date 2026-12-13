# Division board and monthly CampusSync pulse

## What the board measures

The board ranks divisions by the raw number of voluntary submissions to the
monthly, fixed-choice question: “What should CampusSync improve first?” It is
an engagement indicator, not an academic score or participation rate. Verified
division sizes and student-to-division membership are not available, so the
counts cannot be normalized or treated as fair comparisons. It never ranks
students or uses personal task, study, attendance, or timetable activity.

Each browser profile can submit once per monthly pulse. The count is therefore
browser-profile participation, not a verified count of distinct students. A
shared browser shares one ballot; clearing site data or using another browser
can create another ballot. The board is unavailable until at least two
divisions each have 20 submissions. Treat it as approximate product feedback,
not official reporting or a contest between differently sized cohorts.

## Privacy rules

- Participation is optional and requires an explicit confirmation.
- Answers use a fixed list; there is no free-text field.
- The response row stores only survey key, month, selected branch and division,
  fixed-choice answer, submission date, and a one-way hash of a random browser
  token. The hash is scoped to the month so it cannot link a browser between
  monthly pulses.
- The response row has no account ID, name, PRN, email, IP address, or exact
  submission time. Sign-in gates access, but the response is not saved against
  the signed-in account. The web server still processes the authenticated
  request to authorize access.
- Division results appear only at 20 or more submissions. Individual answer
  categories with fewer than five responses are hidden. Displayed counts are
  rounded to the nearest five. The board ranks eligible divisions only, and
  not individual students.
- Responses older than 90 days are purged on startup and whenever the pulse API
  is used. Students can withdraw the current month’s response from the same
  browser profile; the withdrawal removes it from future aggregates.
- The selected cohort is checked against published timetable cohorts. There is
  no verified student-to-division roster in the current account model, so the
  cohort label is not proof of enrollment. Do not use this board for official
  reporting or decisions about students.
- The board counts raw submissions because there is no trusted division-size
  denominator. It must not be described as a response rate or used to compare
  student participation across divisions.

## API

All routes require a signed-in session. No route returns individual response
rows.

```http
GET  /api/community/pulse
POST /api/community/pulse/responses
POST /api/community/pulse/withdraw
```

The response submission body is limited to the fixed answer key, the saved
branch/division, a random UUIDv4 browser token, and explicit consent. The
server stores a month-scoped SHA-256 digest of the token, not the token itself.
The dashboard returns only thresholded aggregates and approximate counts.
