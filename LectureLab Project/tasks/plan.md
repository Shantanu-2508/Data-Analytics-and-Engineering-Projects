# Implementation Plan: LectureLab

Source requirements: `LectureLab_Codex_Master_Prompt.md` and `LectureLab_Certificate_Project_Brief_EN.pdf`.

## Overview

Build the certificate project in the current workspace root: a Streamlit application that sends a public YouTube lecture to Gemini once for structured notes, then derives flashcards and quiz questions from those notes. Python validates and grades quiz answers, while session state prevents duplicate calls across reruns.

## Decisions

- Keep the required files (`app.py`, `gemini_client.py`, `helpers.py`, `config.py`) in the workspace root; do not add a nested `lecturelab/lecturelab` directory.
- Preserve `MODEL = "gemini-3.8-flash"` and the documented `client.interactions.create(...)` pattern.
- Read the key from `.env`/environment variables, support the placeholder as missing, and never log or display the key.
- Use the exact required helper function boundaries and session-state keys. Keep UI-triggered Gemini failures friendly and recoverable.
- Leave deployment, publication, screenshots, and submission links pending until genuine credentials/assets/account actions are available.

## Ordered Phases

1. **Setup:** dependencies, ignored local key placeholder, constants, and `get_client()`.
2. **Structured notes:** schemas/prompts, YouTube URL parsing, video request, call/usage logging, and notes extraction.
3. **Streamlit shell:** session state, reset, sidebar, input, and notes screen.
4. **Flashcards:** notes-only generation, flip/next navigation, and wraparound.
5. **Quiz:** output validation, Python grading, form submission, feedback, score, and retake.
6. **Errors:** friendly error mapping and clean state after failed calls.
7. **Usage and handoff:** usage metrics/table, full README, screenshot guidance, demo recording plan, and deployment/publishing instructions.

## Verification

- Compile every Python source with the available Python 3.12.14 runtime.
- Run direct checks for all required URL formats, quiz validation/grading, friendly errors, and usage totals.
- Inspect source for required names, state keys, model/API pattern, `.env` ignore rules, and the absence of credentials.
- Mark live Gemini, Streamlit UI, deployment, screenshots, GitHub publication, and WhatsApp submission as unverified because this workspace has no API key, user Python installation, Git repository, or connected deployment/submission account.

## Risks and Limits

| Risk | Impact | Mitigation |
|---|---|---|
| No local API key/account is configured | Live Gemini calls cannot be verified | Keep key outside source, add `.env` placeholder, and include exact setup steps |
| Standard Windows `py` launcher is missing | The usual fresh-setup commands cannot run from this shell | The project-local `.venv` was created with bundled Python 3.12.14; run it directly |
| No Gemini account key is configured | Account entitlement and live model access remain unknown | Keep the prescribed model/API unchanged; request the user to add their own key locally |
| No genuine generated content or deployment is available | Screenshots and links cannot be completed honestly | Create screenshot folder and provide capture/deploy/submission checklists |
