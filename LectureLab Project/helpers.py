"""Plain Python validation, grading, error messages, and usage calculations."""

import re
from urllib.parse import parse_qs, urlparse


def youtube_id(url):
    """Return an 11-character ID from supported public YouTube URL formats."""
    if not isinstance(url, str) or not url.strip():
        return None

    cleaned_url = url.strip()
    try:
        parsed_url = urlparse(cleaned_url)
    except ValueError:
        return None

    if parsed_url.scheme.lower() not in {"http", "https"}:
        return None

    host = (parsed_url.hostname or "").lower()
    candidate = None

    if host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed_url.path.rstrip("/") == "/watch":
            candidate = parse_qs(parsed_url.query).get("v", [None])[0]
        elif parsed_url.path.startswith("/shorts/"):
            candidate = parsed_url.path.split("/shorts/", 1)[1].split("/", 1)[0]
    elif host in {"youtu.be", "www.youtu.be"}:
        candidate = parsed_url.path.lstrip("/").split("/", 1)[0]

    if not isinstance(candidate, str):
        return None

    video_id = candidate[:11]
    if len(video_id) != 11 or re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) is None:
        return None
    return video_id


def validate_quiz(questions):
    """Drop malformed quiz questions and report the first problem for each one."""
    good_questions = []
    problems = []

    if not isinstance(questions, list):
        return good_questions, ["Quiz: questions must be a list"]

    for question_number, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            problems.append(f"Q{question_number}: is not an object")
            continue

        options = question.get("options")
        if not isinstance(options, list):
            option_count = 0
        else:
            option_count = len(options)
        if option_count != 4:
            problems.append(
                f"Q{question_number}: has {option_count} options (expected 4)"
            )
            continue

        correct_index = question.get("correct_index")
        if (
            not isinstance(correct_index, int)
            or isinstance(correct_index, bool)
            or correct_index not in (0, 1, 2, 3)
        ):
            problems.append(
                f"Q{question_number}: correct_index {correct_index} is out of range"
            )
            continue

        if not all(isinstance(option, str) for option in options):
            problems.append(f"Q{question_number}: options must all be strings")
            continue

        normalized_options = [option.strip().lower() for option in options]
        if len(set(normalized_options)) != 4:
            problems.append(f"Q{question_number}: duplicate options")
            continue

        if not isinstance(question.get("question"), str) or not question["question"].strip():
            problems.append(f"Q{question_number}: missing question text")
            continue
        if not isinstance(question.get("explanation"), str):
            problems.append(f"Q{question_number}: missing explanation")
            continue

        good_questions.append(question)

    return good_questions, problems


def grade_quiz(questions, answers):
    """Compare each selected option with its answer key using Python."""
    score = 0
    results = []

    for question, chosen in zip(questions, answers):
        correct = question["options"][question["correct_index"]]
        is_correct = chosen == correct
        if is_correct:
            score += 1
        results.append(
            {
                "chosen": chosen,
                "correct": correct,
                "is_correct": is_correct,
            }
        )

    return score, results


def friendly_error(error):
    """Map common Gemini errors to brief, actionable messages."""
    error_text = str(error)
    lowered_error = error_text.lower()

    if any(term in lowered_error for term in ("429", "quota", "resource_exhausted")):
        return "Too many requests. Wait a minute and try again."

    if any(
        term in lowered_error
        for term in ("private", "unlisted", "permission", "not found", "400")
    ):
        return "Couldn't read this video. Make sure it's a public YouTube video."

    return "Something went wrong: " + error_text


def summarize_log(log):
    """Return call count, reported token total, and elapsed seconds."""
    entries = log if isinstance(log, list) else []
    total_calls = len(entries)
    total_tokens = 0
    total_seconds = 0.0

    for entry in entries:
        if not isinstance(entry, dict):
            continue

        for token_key in ("input_tokens", "output_tokens"):
            token_count = entry.get(token_key)
            if isinstance(token_count, int) and not isinstance(token_count, bool):
                total_tokens += token_count

        seconds = entry.get("seconds")
        if isinstance(seconds, (int, float)) and not isinstance(seconds, bool):
            total_seconds += seconds

    return total_calls, total_tokens, round(total_seconds, 1)
