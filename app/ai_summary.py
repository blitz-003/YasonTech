"""BONUS-2: optional short summary from an LLM with an offline fallback."""

import json
import os
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "gpt-4o-mini"
API_URL = "https://api.openai.com/v1/chat/completions"
TIMEOUT_SECONDS = 10
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"


def _load_dotenv(path=None, environ=None):
    # BONUS-2: load the key from a gitignored .env file instead of hard-coding
    # it. Real process environment variables always win over the file.
    environ = os.environ if environ is None else environ
    env_file = Path(path) if path else ENV_PATH
    try:
        content = env_file.read_text(encoding="utf-8")
    except OSError:
        return
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in environ:
            environ[key] = value


_load_dotenv()


def _fallback_summary(context):
    # BONUS-2: deterministic local text used when no API key is configured or
    # the call fails, so document generation never depends on the network.
    applicant = context.get("applicant_name") or "The applicant"
    summary = (
        f"{applicant} submitted {context.get('item_count', 0)} item(s) on "
        f"{context.get('application_date')}."
    )
    if context.get("total_display"):
        summary += f" Total: {context['total_display']}."
    if context.get("is_priority"):
        summary += " This is a priority application."
    return summary


def _prompt(context):
    items = "; ".join(
        f"{item.get('description', '')} ({item.get('amount_display', '')})"
        for item in context.get("items", [])
    )
    return (
        "Write one short, neutral English paragraph (max 40 words) summarising "
        "this application for an internal fee document. Do not invent facts.\n"
        f"Applicant: {context.get('applicant_name')}\n"
        f"Address: {context.get('address') or 'not provided'}\n"
        f"Application date: {context.get('application_date')}\n"
        f"Reference: {context.get('reference_number') or 'none'}\n"
        f"Priority: {'yes' if context.get('is_priority') else 'no'}\n"
        f"Items: {items}\n"
        f"Total: {context.get('total_display')}\n"
    )


def _call_llm(prompt, api_key):
    # BONUS-2: use the standard library so no extra package is required. The key
    # comes from the gitignored .env file (loaded into the environment) and is
    # never logged or written to disk.
    payload = json.dumps(
        {
            "model": os.environ.get("OPENAI_MODEL", DEFAULT_MODEL),
            "messages": [
                {"role": "system", "content": "You write concise application summaries."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"].strip()


def generate_summary(context):
    """Return an LLM summary when a key is configured, else a local fallback."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return _fallback_summary(context)
    try:
        summary = (_call_llm(_prompt(context), api_key) or "").strip()
    except Exception:
        # BONUS-2: a network/API failure must never break the document.
        return _fallback_summary(context)
    return summary or _fallback_summary(context)
