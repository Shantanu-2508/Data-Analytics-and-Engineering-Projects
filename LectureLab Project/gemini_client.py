"""The only module that communicates directly with Gemini."""

import json
import os
import time

from dotenv import load_dotenv

from config import (
    FLASHCARD_PROMPT,
    FLASHCARD_SCHEMA,
    MODEL,
    NOTES_PROMPT,
    NOTES_SCHEMA,
    QUIZ_PROMPT,
    QUIZ_SCHEMA,
)


def get_client():
    """Create the Gemini client, or return None when no usable key is configured."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if (
        not api_key
        or not api_key.strip()
        or api_key.strip().lower() in {"your-key-here", "your_gemini_api_key"}
    ):
        return None

    from google import genai

    return genai.Client(api_key=api_key.strip())


def video_part(youtube_link):
    """Build the video item expected by the Gemini Interactions API."""
    return {"type": "video", "uri": youtube_link}


def call_gemini(client, contents, log, step, schema=None):
    """Call Gemini once, record timing/token usage, and parse structured JSON when asked."""
    started_at = time.time()
    interaction = None

    try:
        if schema is None:
            interaction = client.interactions.create(
                model=MODEL,
                input=contents,
            )
        else:
            interaction = client.interactions.create(
                model=MODEL,
                input=contents,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
            )
    finally:
        elapsed_seconds = round(time.time() - started_at, 2)
        usage = getattr(interaction, "usage", None)
        input_tokens = getattr(usage, "total_input_tokens", None)
        output_tokens = getattr(usage, "total_output_tokens", None)

        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool):
            input_tokens = None
        if not isinstance(output_tokens, int) or isinstance(output_tokens, bool):
            output_tokens = None

        log.append(
            {
                "step": step,
                "seconds": elapsed_seconds,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }
        )

    if schema is not None:
        return json.loads(interaction.output_text)
    return interaction.output_text


def extract_notes(client, youtube_link, level, language, log):
    """Send the lecture video once and return the structured notes dictionary."""
    prompt = NOTES_PROMPT.format(level=level, language=language)
    contents = [
        video_part(youtube_link),
        {"type": "text", "text": prompt},
    ]
    return call_gemini(
        client,
        contents,
        log,
        step="notes",
        schema=NOTES_SCHEMA,
    )


def make_flashcards(client, notes, count, language, log):
    """Create flashcards using the saved notes, without resending the video."""
    notes_text = json.dumps(notes, ensure_ascii=False)
    prompt = FLASHCARD_PROMPT.format(
        count=count,
        language=language,
        notes=notes_text,
    )
    result = call_gemini(
        client,
        prompt,
        log,
        step="flashcards",
        schema=FLASHCARD_SCHEMA,
    )
    return result["cards"]


def make_quiz(client, notes, count, language, log):
    """Create quiz questions from the saved notes, without resending the video."""
    notes_text = json.dumps(notes, ensure_ascii=False)
    prompt = QUIZ_PROMPT.format(
        count=count,
        language=language,
        notes=notes_text,
    )
    result = call_gemini(
        client,
        prompt,
        log,
        step="quiz",
        schema=QUIZ_SCHEMA,
    )
    return result["questions"]
