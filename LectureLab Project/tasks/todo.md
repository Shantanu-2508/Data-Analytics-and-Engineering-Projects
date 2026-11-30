# LectureLab Work Checklist

## Phase 1 — Setup
- [x] Add required dependencies, ignored `.env` placeholder, and `.gitignore` before any commit.
- [x] Add the required model, language, and level constants.
- [x] Implement missing-key-safe `get_client()`.
- [x] Verify interpreter availability, SDK availability, and model/API documentation.
- [x] Check the no-key `get_client()` branch with empty, placeholder, and whitespace values (using a stub for `load_dotenv`).
- [x] Install dependencies into `.venv` with wheel-only pip installation.
- [x] Verify `.env` placeholder handling with real `python-dotenv`; installed SDK exposes `client.interactions.create(...)`.
- [x] Run `pip check` — no broken requirements found.
- [x] Short public-video Gemini smoke test reported successful by the user.
- [ ] Test the required 10–20 minute lecture and record actual usage metadata.

## Phase 2 — Structured notes
- [x] Add notes/flashcard/quiz schemas and prompts.
- [x] Implement YouTube ID extraction and `video_part()`.
- [x] Implement the single Gemini call/logging path and notes extraction.
- [x] Run direct URL checks with the available Python runtime.

## Phase 3 — Streamlit app
- [x] Implement the required session state, reset, input screen, sidebar, notes screen, and tabs.
- [x] Persist notes before rerunning and handle missing key/invalid links.
- [x] Streamlit AppTest: app startup, exact missing-key message, invalid URL message with no Gemini log entry, and New video reset.
- [x] User reports the short public-video note-generation flow is working.

## Phase 4 — Flashcards
- [x] Implement notes-only card generation and one-card navigation.
- [x] Handle empty cards and loop from the last card to the first.
- [ ] Card-generation/navigation check — requires a real Gemini key and generated cards.

## Phase 5 — Quiz
- [x] Implement quiz generation, validation, grading, form, feedback, score, and retake.
- [x] Run direct checks for malformed questions, scoring, and unanswered answers.
- [ ] Quiz form/feedback/retake UI check — requires generated quiz questions and interactive form answers.

## Phase 6 — Errors
- [x] Implement friendly error mapping and clear partial notes state after a failed call.
- [x] Run direct friendly-error checks.
- [ ] Private-video/live API check — requires a Gemini key and authorized test video.

## Phase 7 — Usage and handoff
- [x] Implement totals, per-call rows, and missing-usage handling.
- [x] Run usage total checks.
- [x] Write setup, workflow, deployment, screenshot, and demo instructions.
- [x] Save the genuine input-screen screenshot provided by the user, labeled as the missing-key state.
- [ ] Check generated-result tabs and usage UI with real API data; capture clean input, notes, cards, quiz, and usage screenshots; deploy, publish, and submit — account/API-key actions remain with the user.
