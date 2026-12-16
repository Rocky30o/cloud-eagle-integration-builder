"""Downloads an API documentation page and turns it into clean text."""
import requests
from bs4 import BeautifulSoup

MAX_CHARS = 60000       # keep the prompt a sensible size
MIN_USEFUL_CHARS = 1500  # below this, the page is probably JavaScript-rendered


def fetch_docs(url: str) -> dict:
    """Return {"ok": bool, "text": str, "warning": str | None}."""
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "text": "", "warning": "URL must start with http:// or https://"}

    try:
        response = requests.get(
            url,
            timeout=20,
            headers={"User-Agent": "IntegrationBuilder/1.0 (student prototype)"},
        )
        response.raise_for_status()
    except requests.RequestException as error:
        return {"ok": False, "text": "", "warning": f"Could not download the page: {error}"}

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    clean_text = "\n".join(lines)[:MAX_CHARS]

    warning = None
    if len(clean_text) < MIN_USEFUL_CHARS:
        warning = (
            f"Only {len(clean_text)} characters were found. This page is probably "
            "rendered by JavaScript. Paste the documentation text manually instead."
        )

    return {"ok": len(clean_text) >= MIN_USEFUL_CHARS, "text": clean_text, "warning": warning}


def load_docs_from_file(path: str) -> dict:
    """Fallback: read documentation text you copied into a .txt file."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            text = file.read()[:MAX_CHARS]
    except OSError as error:
        return {"ok": False, "text": "", "warning": f"Could not read file: {error}"}
    return {"ok": bool(text.strip()), "text": text, "warning": None}