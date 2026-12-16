
"""Analyse API documentation using Gemini and return structured JSON."""

import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

MAX_RETRIES = 4

ANALYSIS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "api_name": {"type": "STRING"},
        "base_url": {"type": "STRING"},
        "authentication": {
            "type": "OBJECT",
            "properties": {
                "methods": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"}
                },
                "details": {"type": "STRING"},
                "header_format": {"type": "STRING"}
            },
            "required": ["methods", "details", "header_format"]
        },
        "pagination": {
            "type": "OBJECT",
            "properties": {
                "style": {"type": "STRING"},
                "details": {"type": "STRING"}
            },
            "required": ["style", "details"]
        },
        "rate_limits": {"type": "STRING"},
        "endpoints": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "method": {"type": "STRING"},
                    "path": {"type": "STRING"},
                    "description": {"type": "STRING"},
                    "parameters": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"}
                    },
                    "response_fields": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"}
                    },
                    "relevant_to_requirements": {"type": "BOOLEAN"}
                },
                "required": [
                    "method", "path", "description",
                    "parameters", "response_fields",
                    "relevant_to_requirements"
                ]
            }
        },
        "unverified_items": {
            "type": "ARRAY",
            "items": {"type": "STRING"}
        }
    },
    "required": [
        "api_name", "base_url", "authentication",
        "pagination", "rate_limits", "endpoints",
        "unverified_items"
    ]
}


ANALYSIS_PROMPT = """You are an API documentation analyst.

Read the documentation and return ONLY valid JSON.

STRICT RULES:
- Use ONLY information present in the documentation.
- NEVER invent endpoints, parameters, scopes or authentication methods.
- If information is missing, use "NOT_FOUND_IN_DOCS".
- Add uncertain or missing information to unverified_items.

USER REQUIREMENTS:
{requirements}

DOCUMENTATION:
{docs}
"""


def _get_client():
    """Create Gemini client using the private API key."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Check your .env file."
        )

    return genai.Client(api_key=api_key)


def analyze_docs(docs_text: str, requirements: str) -> dict:
    """Analyse documentation and return a Python dictionary."""

    if not docs_text or not docs_text.strip():
        raise ValueError("Documentation text cannot be empty.")

    if not requirements or not requirements.strip():
        raise ValueError("Please provide integration requirements.")

    client = _get_client()

    prompt = ANALYSIS_PROMPT.format(
        requirements=requirements,
        docs=docs_text
    )

    response = None

    # Retry temporary Gemini server and rate-limit errors.
    for attempt in range(MAX_RETRIES):

        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=ANALYSIS_SCHEMA,
                    temperature=0.1,
              ),
            )

            break

        except errors.APIError as error:

            status_code = getattr(error, "code", None)

            retryable = status_code in (429, 500, 502, 503, 504)

            if not retryable or attempt == MAX_RETRIES - 1:
                raise RuntimeError(
                    f"Gemini API failed. Status: {status_code}. "
                    f"Details: {error}"
                ) from error

            wait_time = 2 ** attempt

            print(
                f"Gemini temporarily unavailable. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)

    if response is None:
        raise RuntimeError("Gemini did not return a response.")

    raw = (response.text or "").strip()

    if not raw:
        raise ValueError("Gemini returned an empty response.")

    # Remove optional Markdown code fences.
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1]).strip()

    try:
        result = json.loads(raw)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Gemini returned invalid JSON: {error}\n"
            f"Response: {raw[:500]}"
        ) from error

    if not isinstance(result, dict):
        raise ValueError("Gemini response must be a JSON object.")

    return result
