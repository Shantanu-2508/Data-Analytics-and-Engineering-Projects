"""Application constants, Gemini prompts, and structured-output schemas."""

MODEL = "gemini-3.8-flash"
LANGUAGES = ["English", "Hindi", "Hinglish"]
LEVELS = ["Beginner", "Intermediate", "Advanced"]

NOTES_PROMPT = """
Create structured study notes for the lecture video.

- Use both the spoken content and visible content, including slides, code, whiteboards, and diagrams.
- Split the video into chapters in time order.
- Use each chapter's actual start time in MM:SS or HH:MM:SS format.
- Give each chapter 3–6 short key points.
- List important key terms with one-line definitions.
- Write for a {level} audience in {language}.
- Include only information supported by the video. Do not invent details.
"""

NOTES_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "chapters": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "start": {"type": "string"},
                    "heading": {"type": "string"},
                    "key_points": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["start", "heading", "key_points"],
            },
        },
        "key_terms": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "term": {"type": "string"},
                    "definition": {"type": "string"},
                },
                "required": ["term", "definition"],
            },
        },
    },
    "required": ["title", "summary", "chapters", "key_terms"],
}

FLASHCARD_PROMPT = """
Create exactly {count} flashcards where possible, in {language}, using only the supplied notes.
Each front should be a short question. Each back should be a concise 1–2 line answer.
Avoid repeated cards and facts that are not present in the notes. Cover important concepts,
definitions, examples, and distinctions.

Notes:
{notes}
"""

FLASHCARD_SCHEMA = {
    "type": "object",
    "properties": {
        "cards": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "front": {"type": "string"},
                    "back": {"type": "string"},
                },
                "required": ["front", "back"],
            },
        }
    },
    "required": ["cards"],
}

QUIZ_PROMPT = """
Create {count} quiz questions from the supplied notes, in {language}.
Each question must have exactly four options and exactly one correct answer.
Set correct_index to the zero-based index (0–3) of the correct option.
Use believable wrong options and give a concise 1–2 line explanation.
Do not write duplicate or ambiguous questions.

Notes:
{notes}
"""

QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "correct_index": {"type": "integer"},
                    "explanation": {"type": "string"},
                },
                "required": [
                    "question",
                    "options",
                    "correct_index",
                    "explanation",
                ],
            },
        }
    },
    "required": ["questions"],
}
