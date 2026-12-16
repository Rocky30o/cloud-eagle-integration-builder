
"""Generate and validate Python integration code using Gemini."""

import ast
import json
import os
import random
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_RETRIES = 4
BASE_WAIT = 2
MAX_SYNTAX_REPAIRS = 1

RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)


GENERATION_PROMPT = """
You are a senior Python API integration engineer.

Generate a clean, reusable Python integration client using ONLY
the API information provided in the analysis JSON.

USER REQUIREMENT:
{requirements}

API ANALYSIS:
{analysis}

REQUIREMENTS FOR GENERATED CODE:

1. Use Python and the requests library.
2. Create a reusable API client class.
3. Use the documented base URL.
4. Read the API token from an environment variable named CALENDLY_API_TOKEN.
5. Never hardcode API credentials.
6. Use the documented Bearer token authentication format.
7. Implement functions only for endpoints present in the analysis.
8. Include organization retrieval if documented.
9. Include organization membership retrieval if documented.
10. Include scheduled event retrieval if documented.
11. Implement pagination only according to documented parameters.
12. Include request timeouts.
13. Include appropriate HTTP error handling.
14. Include basic logging without exposing tokens.
15. Include type hints and docstrings.
16. Use safe default request behavior.
17. Do not invent endpoints, parameters or response fields.
18. Do not execute code or make real API requests.
19. If a requested feature is unsupported by the analysis,
    explain this in a comment rather than inventing an endpoint.

OUTPUT RULES:
- Return ONLY valid Python source code.
- Do not use Markdown code fences.
- Include all necessary imports.
- Include a short example showing how to initialise the client.
- Never include an actual API key.
"""


def _get_client():
    """Create Gemini client using a securely configured API key."""

    api_key = os.getenv("GEMINI_API_KEY")

    # Support Streamlit Cloud Secrets and local environment variables.
    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            api_key = None

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. "
            "Configure it in Streamlit Secrets or your local .env file."
        )

    return genai.Client(api_key=api_key)


def _clean_code(raw_code: str) -> str:
    """Remove optional Markdown fences from generated code."""

    raw_code = (raw_code or "").strip()

    if raw_code.startswith("```"):
        lines = raw_code.splitlines()
        lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        raw_code = "\n".join(lines).strip()

    return raw_code


def _validate_code(code: str) -> None:
    """Check that generated output looks like valid Python."""

    if not code or not code.strip():
        raise ValueError("No Python code was generated.")

    if not re.search(
        r"^\s*(import |from )",
        code,
        re.MULTILINE
    ):
        raise ValueError(
            "Generated output does not look like Python code."
        )

    try:
        ast.parse(code)
    except SyntaxError as error:
        raise ValueError(
            f"Generated Python contains a syntax error: {error}"
        ) from error


def _generate_with_retries(client, prompt: str):
    """Call Gemini and retry temporary API failures."""

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1
                )
            )

            if not response or not response.text:
                raise RuntimeError(
                    "Gemini returned an empty response."
                )

            return response

        except errors.APIError as error:
            status = getattr(error, "code", None)

            try:
                status = int(status)
            except (TypeError, ValueError):
                status = None

            if status not in RETRYABLE_STATUS_CODES:
                raise RuntimeError(
                    f"Gemini API failed. Status: {status}. "
                    f"Details: {error}"
                ) from error

            if attempt == MAX_RETRIES - 1:
                raise RuntimeError(
                    f"Gemini remained unavailable after "
                    f"{MAX_RETRIES} attempts. "
                    f"Status: {status}. Details: {error}"
                ) from error

            wait = BASE_WAIT * (2 ** attempt)
            wait += random.uniform(0, 1)

            print(
                f"Gemini temporarily unavailable. "
                f"Retrying in {wait:.1f} seconds..."
            )

            time.sleep(wait)

    raise RuntimeError("Gemini request failed.")


def _repair_code(client, code: str, syntax_error: str) -> str:
    """Ask Gemini to repair Python syntax without changing API logic."""

    repair_prompt = f"""
You are a Python syntax repair assistant.

The following generated Python code has a syntax error.

SYNTAX ERROR:
{syntax_error}

ORIGINAL PYTHON CODE:
{code}

TASK:
1. Fix the Python syntax and indentation errors.
2. Preserve the existing API integration logic.
3. Do not invent API endpoints or parameters.
4. Do not remove required functionality.
5. Keep environment-variable-based authentication.
6. Do not add real credentials.
7. Do not execute the code or make API requests.

Return ONLY the complete corrected Python source code.
Do not use Markdown code fences.
"""

    response = _generate_with_retries(client, repair_prompt)

    repaired_code = _clean_code(response.text or "")

    if not repaired_code:
        raise ValueError("Gemini returned empty repaired code.")

    return repaired_code


def generate_integration(
    analysis: dict,
    requirements: str
) -> str:
    """Generate, validate and repair Python integration code."""

    if not isinstance(analysis, dict):
        raise ValueError("Analysis must be a JSON dictionary.")

    if not analysis.get("endpoints"):
        raise ValueError("No documented endpoints were found.")

    if not requirements or not requirements.strip():
        raise ValueError("Integration requirements cannot be empty.")

    client = _get_client()

    prompt = GENERATION_PROMPT.format(
        requirements=requirements,
        analysis=json.dumps(analysis, indent=2)
    )

    response = _generate_with_retries(client, prompt)

    code = _clean_code(response.text or "")

    if not code:
        raise ValueError("Gemini returned empty generated code.")

    # First validation attempt.
    try:
        _validate_code(code)

    except ValueError as original_error:
        print(
            "Generated code failed syntax validation. "
            "Attempting one automatic repair..."
        )

        if MAX_SYNTAX_REPAIRS < 1:
            raise original_error

        # Repair the code once, then validate it again.
        code = _repair_code(
            client,
            code,
            str(original_error)
        )

        _validate_code(code)

    return code


def save_integration(
    code: str,
    output_path: str = "generated/calendly_integration.py"
) -> str:
    """Validate and save generated integration code."""

    if not code or not code.strip():
        raise ValueError("Cannot save empty integration code.")

    _validate_code(code)

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    destination.write_text(code, encoding="utf-8")

    return str(destination)
