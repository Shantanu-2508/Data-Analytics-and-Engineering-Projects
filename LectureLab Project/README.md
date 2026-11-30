# LectureLab — YouTube Lecture to Study Kit

LectureLab turns a **public YouTube lecture** into a quick summary, structured chapter notes, revision flashcards, and an automatically graded quiz. Gemini reads the video once; later study materials are generated from the saved notes. Python validates and grades the quiz, and the Usage tab reports calls, tokens, and elapsed time.

> **Learning note:** This project is intended to be reviewed and understood. The certificate brief asks students to use AI to understand concepts and functions rather than submit code blindly. Read each function and run the app yourself before presenting it.

## Problem

Students can spend an hour watching a lecture and still struggle to remember its main ideas. LectureLab gives them a short set of notes and active-recall tools based on what the lecture actually says and shows.

## Features

- Video-aware notes from spoken and visible lecture content, organized by chapter and timestamp.
- Flashcards generated from notes, with flip, next, and wraparound navigation.
- Multiple-choice quizzes with four options, output validation, Python grading, explanations, and retakes.
- A Usage tab with Gemini call count, reported token totals, elapsed time, and a row for each call.
- Friendly errors for missing keys, quota limits, and private or unlisted videos.

## Technologies

- Python
- Streamlit
- Google's `google-genai` SDK and Gemini Interactions API
- `python-dotenv`
- Streamlit session state

The required model is `gemini-3.8-flash`. Flashcards and quizzes use saved notes rather than resending the video.

## Project structure

The workspace root is the project root; there is no extra nested `lecturelab/lecturelab` directory.

```text
.
├── app.py
├── gemini_client.py
├── helpers.py
├── config.py
├── requirements.txt
├── .env                   # local key placeholder; ignored by Git
├── .gitignore
├── README.md
├── screenshots/           # genuine screenshots can be added here
└── tasks/                 # build plan and phase checklist
```

`app.py` owns the Streamlit screens and session state. `gemini_client.py` owns all direct Gemini calls. `helpers.py` contains plain Python validation and calculations. `config.py` contains only constants, prompts, and JSON schemas.

## Setup on Windows

Install Python 3.12 and make sure the Python launcher (`py`) is available when setting up a fresh copy. This workspace now has a project-local `.venv` created with bundled Python 3.12.14 and the required dependencies installed: Streamlit 1.67.0, `google-genai` 3.6.1, and `python-dotenv` 1.2.4. The normal Windows `py` launcher is not installed on this machine.

From this project folder, run:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

## Configure the Gemini API key

The local `.env` file is ignored by Git and contains a placeholder. Create or copy your key from [Google AI Studio's API keys page](https://aistudio.google.com/app/apikey), then replace the placeholder locally:

```env
GEMINI_API_KEY=your-real-key
```

Never put a real key in source code, README text, screenshots, Git history, or chat. The app reads the key from `.env`/environment variables and also works with environment-based secrets on Streamlit Community Cloud. If the key is missing or still the placeholder, the app displays the required missing-key message.

## Run locally

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Paste a **public** YouTube link, select a language and difficulty, then click **Build Study Kit**. Private and unlisted videos are not supported by the project brief.

## How the workflow works

1. `youtube_id()` accepts supported YouTube URL formats and rejects non-YouTube hosts before making an API call.
2. `extract_notes()` sends the video item and a language/level prompt to Gemini once. Structured output is parsed into a Python dictionary.
3. The notes are saved to session state immediately, so tabs and Streamlit reruns do not regenerate them.
4. `make_flashcards()` and `make_quiz()` send the saved notes to Gemini, not the video.
5. `validate_quiz()` removes malformed questions. `grade_quiz()` compares the selected answer with the answer key in Python.
6. Each call adds duration and any token usage metadata Gemini reported to the usage log.

## Session state

The app initializes the required keys only when they are missing:

| Key | Purpose |
|---|---|
| `link` | Clean YouTube watch URL |
| `notes` | Structured notes dictionary |
| `cards` | Generated flashcard list |
| `card_pos` | Current flashcard index |
| `flipped` | Whether the current card shows its answer |
| `quiz` | Validated quiz questions |
| `quiz_problems` | Reasons generated questions were dropped |
| `quiz_submitted` | Whether answers have been graded |
| `log` | Gemini call timings and reported token counts |

**New video** clears these values and old quiz answer widget keys.

## Quiz validation and grading

Each generated question must have exactly four string options, a `correct_index` from 0 to 3, and no duplicate options after trimming and case-folding. Malformed questions are dropped with a numbered message. A radio group starts with no selected option. On submission, Python checks answers, treats skipped answers as incorrect, shows each correct answer and explanation, and calculates the score and percentage. **Retake quiz** removes the previous answers but keeps the generated questions.

## Usage tracking

The Usage tab shows API calls, reported tokens, total seconds, and a table with one row per attempted Gemini call. If a call has no usage metadata, the log records unknown token counts as `None` and shows a note; the total only includes token counts reported by Gemini. Opening the tab does not call Gemini.

The certificate brief also mentions assumed input/output token rates. This app does not show a price estimate because those assignment rates are not Google's current live pricing and their units are ambiguous. No token count is fabricated.

## Errors and video access

- Missing key: `API key missing. Add GEMINI_API_KEY to your .env file.`
- Invalid URL: `That doesn't look like a YouTube video link.`
- Quota/rate limit: `Too many requests. Wait a minute and try again.`
- Private, unlisted, or inaccessible video: `Couldn't read this video. Make sure it's a public YouTube video.`

Other errors are shown with a short friendly prefix, and the app does not show a traceback to the student. Only public videos can be used. Gemini access, account entitlement, and video availability can vary by API account.

## Streamlit Community Cloud deployment

1. Create a **public GitHub repository** and push the project files. Keep `.env` out of Git; `.gitignore` contains the required `.env` entry.
2. In Streamlit Community Cloud, create an app from the repository and choose `app.py` as the entry point.
3. In the app's Secrets settings, add:

   ```toml
   GEMINI_API_KEY = "your-real-key"
   ```

4. Deploy and open the resulting URL. Test a public lecture, generated notes, cards, quiz, and usage rows before sharing the live link.
5. Add the actual live URL here only after deployment and browser verification.

**Live app:** Not deployed yet.

## Screenshots

The provided genuine app screenshot confirms the local input screen is running. It shows the expected missing-key message, so it documents setup status rather than a completed study kit:

![LectureLab input screen showing the missing API key message](screenshots/input-missing-key.png)

After adding your real key, capture a clean input screen and generated screens, then save them in `screenshots/` for:

- Input screen
- Generated notes and video screen
- Flashcards tab
- Quiz tab
- Usage tab

Do not use fabricated or sample screenshots. Capture them from the running app after personally checking each screen. The generated notes, flashcards, quiz, and usage screenshots are still missing.

## 60–90 second demo recording plan

Record a 60–90 second screen capture with a public 10–20 minute lecture:

1. **0–10 seconds:** Paste the lecture link and click **Build Study Kit**.
2. **10–25 seconds:** Show the video, title, summary, timestamps, and a few chapter notes.
3. **25–40 seconds:** Open **Flashcards**; demonstrate **Flip** and **Next**.
4. **40–65 seconds:** Open **Quiz**, answer a few questions, submit, and show the score and explanations.
5. **65–80 seconds:** Open **Usage** and show calls, tokens, time, and the per-call table.

The demo has not been recorded yet. Do not claim a recording or link exists until it has been captured and uploaded.

## GitHub and certificate submission

Before publishing, review the project, verify `.env` is ignored, and check the staged changes for secrets. Initialize Git and publish only when you are ready:

```powershell
git init
git add .
git status --short
git diff --cached
git commit -m "Build LectureLab study kit"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Create a public repository under your own GitHub account, replace the example remote URL with its real URL, and verify `.env` is not staged before committing. No repository has been created or published from this workspace.

The brief's WhatsApp message requires your name, email, public repository URL, live app URL, and demo video URL. Those details are intentionally left for you to fill in after the project is reviewed and deployed. No message has been sent.

```text
OUTPUT
Name      : Your Name
Email     : Your Email
Repo link : Your Public GitHub Repository URL
Live app  : Your Streamlit Community Cloud URL
Demo video: Your Demo Video URL
```

The certificate brief lists `9175312389` as the recipient. Send the message yourself only after all five real details are ready.

## Current project status

Code and dependencies are prepared. Streamlit AppTest checks passed for app startup, the missing-key message, invalid-link rejection without an API call, and New video state reset. The user reports that a short public-video note-generation smoke test is working. The required 10–20 minute lecture check, generated flashcards, quiz and usage checks, remaining screenshots, deployment, GitHub publication, demo recording, and WhatsApp submission are still outstanding. See `tasks/todo.md` for the phase checklist.
