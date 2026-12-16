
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

ANALYSIS_PROMPT = """You are an API documentation analyst.

Read the documentation and return ONLY valid JSON.

STRICT RULES:
- Use ONLY information present in the documentation.
- NEVER invent endpoints, parameters, scopes or authentication methods.
- If information is missing, use "NOT_FOUND_IN_DOCS".
- Add uncertain or missing information to unverified_items.

JSON shape:
{{
  "api_name": "string",
  "base_url": "string",
  "authentication": {{
    "methods": [],
    "details": "string",
    "header_format": "string"
  }},
  "pagination": {{
    "style": "string",
    "details": "string"
  }},
  "rate_limits": "string",
  "endpoints": [
    {{
      "method": "GET",
      "path": "/example",
      "description": "string",
      "parameters": [],
      "response_fields": [],
      "relevant_to_requirements": true
    }}
  ],
  "unverified_items": []
}}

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
