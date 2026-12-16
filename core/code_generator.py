
"""Generate Python integration code from analysed API documentation."""

import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_RETRIES = 4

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
    """Create Gemini client using the environment API key."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Check your .env file."
        )

    return genai.Client(api_key=api_key)


def _clean_code(raw_code: str) -> str:
    """Remove optional Markdown fences from generated code."""

    raw_code = raw_code.strip()

    if raw_code.startswith("```"):
        lines = raw_code.splitlines()

        if lines[-1].strip() == "```":
            lines = lines[:-1]

        lines = lines[1:]
        raw_code = "\n".join(lines).strip()

    return raw_code


def generate_integration(
    analysis: dict,
    requirements: str
) -> str:
    """Generate Python integration code from API analysis."""

    if not isinstance(analysis, dict):
        raise ValueError("Analysis must be a JSON dictionary.")

    if not analysis.get("endpoints"):
        raise ValueError("No documented endpoints were found.")

    client = _get_client()

    prompt = GENERATION_PROMPT.format(
        requirements=requirements,
        analysis=json.dumps(analysis, indent=2)
    )

    response = None

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "temperature": 0.1
                }
            )
            break

        except errors.APIError as error:
            status = getattr(error, "code", None)

            if status not in (429, 500, 502, 503, 504):
                raise RuntimeError(
                    f"Gemini generation failed: {error}"
                ) from error

            if attempt == MAX_RETRIES - 1:
                raise RuntimeError(
                    f"Gemini remained unavailable: {error}"
                ) from error

            wait = 2 ** attempt
            print(f"Retrying code generation in {wait} seconds...")
            time.sleep(wait)

    if response is None or not response.text:
        raise RuntimeError("Gemini returned an empty code response.")

    code = _clean_code(response.text)

    if not code:
        raise ValueError("No Python code was generated.")

    # Basic output sanity check. This does not prove the code is safe.
    if not re.search(r"^\s*(import |from )", code, re.MULTILINE):
        raise ValueError("Generated output does not look like Python code.")

    return code


def save_integration(
    code: str,
    output_path: str = "generated/calendly_integration.py"
) -> str:
    """Save generated integration code to a Python file."""

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    destination.write_text(code, encoding="utf-8")

    return str(destination)
