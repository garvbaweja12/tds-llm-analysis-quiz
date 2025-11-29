import os

from google import genai


MODEL_NAME = "gemini-2.5-flash"


def _load_api_key() -> str:
    """
    Get GEMINI_API_KEY from environment.
    """
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
    return key


def _get_client() -> genai.Client:
    api_key = _load_api_key()
    return genai.Client(api_key=api_key)


def analyze_quiz_page(text: str, html: str) -> str:
    """
    Ask Gemini to summarize what the quiz page is asking us to do.
    Used when there's no submit URL (info-only pages).
    """
    client = _get_client()

    prompt = f"""
You are helping to understand a quiz web page for a data task.

PAGE PLAIN TEXT:
----------------
{text[:4000]}

PAGE HTML (TRUNCATED):
----------------------
{html[:6000]}

Summarize in 3–6 bullet points:
- What the question is asking
- What data sources are mentioned (files, APIs, tables, etc.)
- What output / answer format is expected (including any JSON keys)
Use concise markdown bullets.
"""

    resp = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )
    return (resp.text or "").strip()


def ask_answer_value(
    question_context: str,
    data_context: str,
    answer_template: str,
) -> str:
    """
    Ask Gemini to decide what the "answer" field should be,
    given the question text, any parsed data, and a JSON template.
    Returns a plain-text answer (string/number/boolean/JSON) which we will embed
    into the final payload as the value of "answer".
    """
    client = _get_client()

    prompt = f"""
You are helping to solve a data quiz.

QUESTION PAGE TEXT:
-------------------
{question_context[:6000]}

DATA FILES SUMMARY:
-------------------
{data_context[:6000]}

ANSWER JSON TEMPLATE:
---------------------
{answer_template}

Your job:
- Understand the question and the data.
- Decide what the correct value for the "answer" field should be.
- Return ONLY the value for "answer" as plain text.
  - If the answer is a number, return just the number (e.g. 1234)
  - If it's a string, return just the string without additional commentary
  - If it must be a JSON object/array, return only that JSON.

Do NOT include explanations. Only output the raw answer value.
"""

    resp = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )
    return (resp.text or "").strip()
