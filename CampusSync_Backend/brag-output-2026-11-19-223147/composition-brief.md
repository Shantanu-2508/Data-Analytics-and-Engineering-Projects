# Hyperframes Composition Brief: CampusSync

## Objective
Create a polished 20-second launch ad for CampusSync that moves from scattered campus tools to a demonstrated student task flow.

## Output
- Composition directory: `brag-output-2026-11-19-223147/composition/`
- Rendered video: `brag-output-2026-11-19-223147/brag.mp4`
- Format: landscape — 1920x1080, 30fps
- Duration: 20 seconds

## Source Material
- Project root: `C:\Users\shant\OneDrive\Shantanu\CampusSync_Backend`
- Primary files read: `CampusSync_.html`, `api.js`, `main.py`
- Product name: CampusSync
- Tagline / strongest claim: “Stop missing deadlines.”
- Key UI or visual moment to recreate: the dark-mode student dashboard with task form, task list, completion check, and the project’s coral clash alert.
- Copy that must appear verbatim:
  - “Your college life lives in five places”
  - “Classes, deadlines, events and tasks together.”
  - “Tick it off. It stays saved.”
  - “Stop missing deadlines.”
  - “Your whole college week in one app.”

## Creative Direction
- Tone preset: polished
- Creative direction: quiet premium product film for a student tool; one crisp interaction sequence
- Interpretation: restrained transitions, clear type, and enough reading time; no exaggerated product promises
- Angle: Campus life is scattered across five places; CampusSync gathers the week into one view and demonstrates adding and completing a task.
- Hook: five campus tools crowd the frame around the project’s “five places” line, then fold into one dashboard.
- Outro / punchline: CampusSync. “Stop missing deadlines.”
- Avoid: generic SaaS language, abstract filler visuals, real account data, login screens, local addresses, and claims about push delivery or public hosting.

## Visual Identity
- Background: `#0D191B`, with source hero gradient `#101E20`
- Text: `#EAF4F1`; muted copy `#A9BFBC`
- Accent: `#117A76`, with restrained `#F27BA2` coral and `#C5E47A` lime
- Display font: Outfit, a bundled Hyperframes font close to the rounded Bricolage Grotesque display style
- Body font: Inter, a bundled Hyperframes font close to the project’s DM Sans body style
- Visual references from project: phone-shaped daily task dashboard, progress bar, colored task rows, coral clash banner, rounded teal controls

## Storyboard
Use the full storyboard in `brag-plan.md` as the creative contract:
1. Five places — 3.2s — labeled tool chips gather into one view.
2. One dashboard — 3.6s — recreate the phone dashboard and clash banner.
3. Add a task — 4.4s — type a fictional task, select a date, click Add task, show its row.
4. Done stays done — 4.4s — check the row, simulate refresh, restore its checked state.
5. CampusSync — 4.4s — brand and project tagline.

## Audio
- Audio role: polished, upbeat bed with restrained UI accents
- Audio arc: warm music starts under the tool stack, supports the dashboard reveal, softens under the task action, and fades under the brand hold
- Music: `assets/music/happy-beats-business-moves-vol-12-by-ende-dot-app.mp3` (CC BY 4.0)
- Music treatment: around 0.18 volume, brief fade-in/out, never above 0.5
- Music cue guidance: bundled preset `assets/music/cues/happy-beats-business-moves-vol-12-by-ende-dot-app.music-cues.json`, 109.96 BPM; candidate strong cues 8.74s, 13.11s, and 17.47s. Use only when readable timing permits.
- Audio-reactive treatment: subtle warmth in an existing dashboard glow if media extraction is available; otherwise document unavailable and keep the composition clean.
- Audio-coupled moments: task submission click; completion check; final brand reveal if the cue does not reduce text hold.
- SFX selection guidance: sparse, quiet, and motion-matched; use the bundled SFX analysis reference if available.
- Exact SFX choice: choose after the motion is implemented; do not stack cues over copy.
- Audio files: copy the selected music and any selected SFX under `composition/assets/`.

## Hyperframes Instructions
Use the current Hyperframes composition and CLI skills when available. Follow native conventions for timing, motion, look, audio, checking, and render. Skip Hyperframes’ generic storyline workflow and do not write a `SPEC.md`; this brief and `brag-plan.md` are the creative contract. Run `hyperframes check` before render. Keep creation/render local. Use no actual database data: all demo names and dates must be fictional stand-ins.
