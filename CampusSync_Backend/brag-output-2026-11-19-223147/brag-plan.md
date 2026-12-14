# Brag Plan: CampusSync

## What is this app?
CampusSync brings students’ classes, assignments, exams, events, announcements, and personal tasks into one campus dashboard.

## The angle
Campus life is scattered across five places; CampusSync gathers the week into one view. The ad opens with the app’s own “five places” problem, then demonstrates a real student task flow: add a task, check it off, refresh, and find it still saved. The tone stays confident and calm, with the interface doing the talking.

## Hook (first 2–3 seconds)
Five labeled campus tools crowd the frame around the line “Your college life lives in five places.” The labels fold into one CampusSync dashboard.

## Key moments (the middle)
- The actual dashboard structure appears: task list, announcements, and a time clash, using fictional demo records only.
- A student adds “Finish physics lab report” with a due date; the task appears in My tasks.
- The student ticks it complete. A quick refresh cue returns to the same saved, checked task.

## Outro / punchline
CampusSync. “Stop missing deadlines.” End on the product name and “Your whole college week in one app.”

## User flow worth showing
Open the student dashboard → add a task and deadline → mark it complete → refresh and see the saved completion. Do not show a real login, email, PRN, access token, or database record.

## Tone
- Preset: polished
- Creative direction: a quiet premium product film for a student tool, with one crisp interaction sequence
- Interpretation: restrained transitions, clear type, and enough time to read each product claim; no exaggerated feature claims.

## Format: landscape — 1920x1080
## Duration: 20 seconds

## Visual identity (from the project)
- Background: `#0D191B` (dark theme) with the original `#101E20` hero gradient
- Accent: `#117A76`, with restrained coral `#F27BA2` and lime `#C5E47A`
- Text: `#EAF4F1`; muted copy `#A9BFBC`
- Display font: Outfit (closest bundled Hyperframes family to the project’s rounded display style)
- Body font: Inter (bundled Hyperframes family; clean match for the project’s DM Sans body style)
- Strongest visual element: the project’s phone-shaped daily dashboard, with progress bar, task rows, and coral time-clash banner.

## Share copy (draft)
CampusSync brings classes, deadlines, events, and personal tasks into one dashboard—and keeps completed tasks saved when you come back. Stop missing deadlines.

## Audio direction
- Role: polished, upbeat bed with light interaction accents
- Music: bundled “Happy Beats / Business Moves, Vol. 12” by Sascha Ende (ende.app), CC BY 4.0
- Music treatment: low, warm bed around 0.18 volume; quick fade-in, soften under the interaction, gentle final fade
- Music cue guidance: bundled cue preset at `composition/assets/music/cues/happy-beats-business-moves-vol-12-by-ende-dot-app.music-cues.json`; 109.96 BPM. Useful strong cues include 8.74s, 13.11s, and 17.47s. Use only when they preserve legibility; staggered text should not be rushed onto close beats.
- Audio-reactive treatment: subtle warmth in the dashboard glow, if the media workflow can extract audio safely; no waveform or pulsing graphics
- SFX posture: sparse and soft; a restrained tap for task submission and a small completion accent
- Audio-coupled moments: the task add click around the 8.74s cue; the completion tick can land on a nearby beat; brand reveal near 17.47s if it fits.
- Restraint rule: keep all notification sounds quiet and never stack effects over readable text.

## Storyboard

### Scene 1 — Five places — 3.2s
Dark project background. “Your college life lives in five places.” Five chips—Google Classroom, Microsoft Teams, WhatsApp groups, College ERP, Trello / Notion—appear around the frame and drift into a compact stack. Keep the actual project wording, but do not show personal messages or accounts.
Sequential/interaction: yes — reveal the five tool labels in two readable groups, then draw them inward.
Audio intent: establish scattered attention, then resolve it.
Audio-coupled idea: soft staggered card accents; no rapid spoken or typed text.
Music: low, warm bed.
Transition mood: clean gather into Scene 2.

### Scene 2 — One dashboard — 3.6s
Recreate the project’s phone dashboard: a progress bar, a few fictional class/task/event rows, and a coral clash banner. Show “Classes, deadlines, events and tasks together.” Do not use database exports or real user details.
Sequential/interaction: yes — the clash banner arrives after the dashboard shell, then the task rows settle.
Audio intent: make the unified view feel calm and useful.
Audio-coupled idea: one understated reveal accent; light motion may follow nearby beats.
Transition mood: soft slide into Scene 3.

### Scene 3 — Add a task — 4.4s
Show the real student dashboard panel and the existing Task/Deadline form. A cursor enters “Finish physics lab report,” selects a fictional date, and activates “Add task.” The new row appears in “My tasks.” Use a fictional demo record, not a captured user session.
Sequential/interaction: yes — type the task, select the date, click Add task, then show the new row.
Audio intent: make the action feel immediate and tangible.
Audio-coupled idea: a quiet keyboard/click sound aligned with the button action.
Transition mood: clean cut to Scene 4.

### Scene 4 — Done stays done — 4.4s
The task row is checked. Briefly show a refresh indicator, then return to the same row still checked. Caption: “Tick it off. It stays saved.” This behavior was confirmed in the local Docker flow.
Sequential/interaction: yes — click the task row, show the checkmark, refresh, restore the checked state.
Audio intent: small, satisfying confirmation without a loud notification.
Audio-coupled idea: completion accent on the check; let the sentence hold long enough to read.
Transition mood: soft fade into Scene 5.

### Scene 5 — CampusSync — 4.4s
Close on the project wordmark recreated from its logo and color palette. Hold “CampusSync” and “Stop missing deadlines.” Add “Your whole college week in one app.” Do not show a local URL, personal contact, or unsupported deployment claim.
Sequential/interaction: none.
Audio intent: confident, warm finish; music fades out cleanly.
Audio-coupled idea: final brand reveal may align near 17.47s if it does not shorten the text hold.
Transition mood: fade to project background.

**Music mood for this video:** warm, polished, lightly upbeat.
**Audio summary:** A restrained business beat supports the shift from scattered campus tools to one useful dashboard, with two quiet UI accents and a short final fade.

## Source and privacy notes
- Primary source: `CampusSync_.html`; backend interaction source: `api.js` and `main.py`.
- All student names, dates, and task examples in the video are fictional stand-ins. Never use the local databases, CSV samples, screenshot data, real contact addresses, or credentials.
- The storyboard avoids promising push delivery; it demonstrates only the dashboard and task behavior verified in the app.
- Music credit: “Music: Sascha Ende, ende.app (CC BY 4.0).”
