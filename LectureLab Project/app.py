"""LectureLab Streamlit application."""

import streamlit as st

from config import LANGUAGES, LEVELS
from gemini_client import (
    extract_notes,
    get_client,
    make_flashcards,
    make_quiz,
)
from helpers import (
    friendly_error,
    grade_quiz,
    summarize_log,
    validate_quiz,
    youtube_id,
)


def init_state():
    """Create the required session-state keys once per browser session."""
    defaults = {
        "link": None,
        "notes": None,
        "cards": None,
        "card_pos": 0,
        "flipped": False,
        "quiz": None,
        "quiz_problems": [],
        "quiz_submitted": False,
        "log": [],
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, list) else value


def reset_state():
    """Clear the current study kit and all quiz answer widgets."""
    defaults = {
        "link": None,
        "notes": None,
        "cards": None,
        "card_pos": 0,
        "flipped": False,
        "quiz": None,
        "quiz_problems": [],
        "quiz_submitted": False,
        "log": [],
    }

    for key in list(st.session_state.keys()):
        if key.startswith("q_"):
            del st.session_state[key]
    st.session_state.pop("youtube_link_input", None)

    for key, value in defaults.items():
        st.session_state[key] = value.copy() if isinstance(value, list) else value

    st.rerun()


def show_input_screen(client, level, language):
    """Render the YouTube-link screen and build notes for a valid public video."""
    st.title("LectureLab")
    st.subheader("Turn a lecture into a study kit")
    st.write("Paste a public YouTube lecture link to create structured notes, flashcards, and a quiz.")

    with st.form("lecture_input_form"):
        youtube_link = st.text_input(
            "YouTube video link",
            placeholder="https://www.youtube.com/watch?v=...",
            key="youtube_link_input",
        )
        build_clicked = st.form_submit_button("Build Study Kit", type="primary")

    if not build_clicked:
        return

    if client is None:
        st.error("API key missing. Add GEMINI_API_KEY to your .env file.")
        return

    video_id = youtube_id(youtube_link)
    if video_id is None:
        st.error("That doesn't look like a YouTube video link.")
        return

    clean_link = "https://www.youtube.com/watch?v=" + video_id
    st.session_state.link = clean_link

    try:
        with st.spinner("Watching the lecture..."):
            notes = extract_notes(
                client,
                clean_link,
                level,
                language,
                st.session_state.log,
            )
            st.session_state.notes = notes
        st.rerun()
    except Exception as error:
        st.session_state.link = None
        st.session_state.notes = None
        st.error(friendly_error(error))


def show_flashcards_tab(client, count, language):
    """Generate and navigate one flashcard at a time."""
    if st.session_state.cards is None:
        if st.button("Generate flashcards", type="primary"):
            if client is None:
                st.error("API key missing. Add GEMINI_API_KEY to your .env file.")
                return
            try:
                cards = make_flashcards(
                    client,
                    st.session_state.notes,
                    count,
                    language,
                    st.session_state.log,
                )
                st.session_state.cards = cards
                st.session_state.card_pos = 0
                st.session_state.flipped = False
                st.rerun()
            except Exception as error:
                st.error(friendly_error(error))
        return

    cards = st.session_state.cards
    if not cards:
        st.info("No flashcards were returned. You can try generating them again with a new video.")
        return

    card = cards[st.session_state.card_pos % len(cards)]
    side_label = "ANSWER" if st.session_state.flipped else "QUESTION"
    card_number = (st.session_state.card_pos % len(cards)) + 1
    st.caption(f"Card {card_number} of {len(cards)} · {side_label}")

    with st.container(border=True):
        content_key = "back" if st.session_state.flipped else "front"
        st.markdown(str(card.get(content_key, "")))

    flip_column, next_column = st.columns(2)
    if flip_column.button("Flip", width="stretch"):
        st.session_state.flipped = not st.session_state.flipped
    if next_column.button("Next", width="stretch"):
        st.session_state.card_pos += 1
        st.session_state.flipped = False


def show_quiz_tab(client, count, language):
    """Generate, validate, display, and grade a quiz using Python."""
    if st.session_state.quiz is None:
        if st.button("Generate quiz", type="primary"):
            if client is None:
                st.error("API key missing. Add GEMINI_API_KEY to your .env file.")
                return
            try:
                generated_questions = make_quiz(
                    client,
                    st.session_state.notes,
                    count,
                    language,
                    st.session_state.log,
                )
                valid_questions, problems = validate_quiz(generated_questions)
                st.session_state.quiz = valid_questions
                st.session_state.quiz_problems = problems
                st.session_state.quiz_submitted = False
                st.rerun()
            except Exception as error:
                st.error(friendly_error(error))
        return

    if st.session_state.quiz_problems:
        dropped_count = len(st.session_state.quiz_problems)
        st.warning(f"{dropped_count} question(s) were dropped because the generated quiz was invalid.")

    questions = st.session_state.quiz
    if not questions:
        st.info("No valid quiz questions were returned.")
        return

    if not st.session_state.quiz_submitted:
        with st.form("quiz_form"):
            for question_number, question in enumerate(questions, start=1):
                st.markdown(f"**Q{question_number}. {question['question']}**")
                st.radio(
                    "Choose one answer",
                    question["options"],
                    index=None,
                    key=f"q_{question_number}",
                    label_visibility="collapsed",
                )
            submitted = st.form_submit_button("Submit answers", type="primary")

        if submitted:
            st.session_state.quiz_submitted = True

    if st.session_state.quiz_submitted:
        answers = [
            st.session_state.get(f"q_{question_number}")
            for question_number in range(1, len(questions) + 1)
        ]
        score, results = grade_quiz(questions, answers)

        for question_number, (question, result) in enumerate(
            zip(questions, results),
            start=1,
        ):
            if result["is_correct"]:
                st.success(f"Q{question_number}: Correct")
            else:
                st.error(f"Q{question_number}: Incorrect")

            chosen_answer = result["chosen"]
            st.write(f"Your answer: {chosen_answer if chosen_answer is not None else 'Not answered'}")
            st.write(f"Correct answer: {result['correct']}")
            st.write(f"Explanation: {question['explanation']}")

        question_total = len(questions)
        percentage = round((score / question_total) * 100) if question_total else 0
        st.metric("Score", f"{score} / {question_total}", f"{percentage}%")

        if st.button("Retake quiz"):
            for question_number in range(1, len(questions) + 1):
                st.session_state.pop(f"q_{question_number}", None)
            st.session_state.quiz_submitted = False
            st.rerun()


def show_usage_tab():
    """Display Gemini call counts, reported tokens, timings, and per-call rows."""
    log = st.session_state.log
    if not log:
        st.write("No AI calls yet.")
        return

    total_calls, total_tokens, total_seconds = summarize_log(log)
    metrics = st.columns(3)
    metrics[0].metric("API calls", total_calls)
    metrics[1].metric("Total tokens", total_tokens)
    metrics[2].metric("Total time (s)", total_seconds)

    if any(
        entry.get("input_tokens") is None or entry.get("output_tokens") is None
        for entry in log
        if isinstance(entry, dict)
    ):
        st.caption(
            "Some calls did not include token-usage metadata; totals include only token counts reported by Gemini."
        )

    rows = [
        {
            "Step": entry.get("step"),
            "Seconds": entry.get("seconds"),
            "Input tokens": entry.get("input_tokens"),
            "Output tokens": entry.get("output_tokens"),
        }
        for entry in log
        if isinstance(entry, dict)
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


st.set_page_config(page_title="LectureLab", page_icon="🎓", layout="wide")

init_state()
client = get_client()

with st.sidebar:
    st.header("Study settings")
    language = st.selectbox("Language", LANGUAGES)
    level = st.selectbox("Level", LEVELS)
    flashcard_count = st.slider("Flashcard count", min_value=5, max_value=20, value=10)
    quiz_count = st.slider("Quiz count", min_value=3, max_value=15, value=5)
    if st.button("New video", width="stretch"):
        reset_state()

if st.session_state.notes is None:
    show_input_screen(client, level, language)
else:
    video_column, notes_column = st.columns([1, 1])
    with video_column:
        st.video(st.session_state.link)
    with notes_column:
        st.title(st.session_state.notes.get("title", "Lecture notes"))
        st.write(st.session_state.notes.get("summary", ""))

    with st.expander("Structured lecture notes", expanded=True):
        for chapter in st.session_state.notes.get("chapters", []):
            st.markdown(f"**{chapter.get('start', '')} · {chapter.get('heading', '')}**")
            for point in chapter.get("key_points", []):
                st.markdown(f"- {point}")

        key_terms = st.session_state.notes.get("key_terms", [])
        if key_terms:
            st.markdown("#### Key terms")
            for key_term in key_terms:
                st.markdown(
                    f"- **{key_term.get('term', '')}:** {key_term.get('definition', '')}"
                )

    flashcards_tab, quiz_tab, usage_tab = st.tabs(["Flashcards", "Quiz", "Usage"])
    with flashcards_tab:
        show_flashcards_tab(client, flashcard_count, language)
    with quiz_tab:
        show_quiz_tab(client, quiz_count, language)
    with usage_tab:
        show_usage_tab()
