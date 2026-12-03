import json
import re
import zipfile
from pathlib import Path

from app import ai_summary, services

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = json.loads(
    (ROOT / "sample_data" / "request_basic.json").read_text(encoding="utf-8")
)


def _context():
    return {
        "applicant_name": "Rahim Uddin",
        "address": "Dhaka",
        "application_date": "03/12/2026",
        "reference_number": None,
        "is_priority": True,
        "items": [{"description": "Application fee", "amount_display": "1,500.00"}],
        "item_count": 1,
        "total_display": "1,500.00",
    }


def test_load_dotenv_reads_key_from_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n\nOPENAI_API_KEY=file-key\nOPENAI_MODEL=file-model\n",
        encoding="utf-8",
    )
    env = {}

    ai_summary._load_dotenv(env_file, env)

    assert env == {"OPENAI_API_KEY": "file-key", "OPENAI_MODEL": "file-model"}


def test_load_dotenv_does_not_override_real_environment(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=file-key\n", encoding="utf-8")
    env = {"OPENAI_API_KEY": "real-key"}

    ai_summary._load_dotenv(env_file, env)

    assert env["OPENAI_API_KEY"] == "real-key"


def test_fallback_used_when_no_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    summary = ai_summary.generate_summary(_context())

    assert "Rahim Uddin" in summary
    assert "1,500.00" in summary
    assert "priority" in summary


def test_llm_result_used_when_key_present(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        ai_summary, "_call_llm", lambda prompt, key: "LLM generated summary"
    )

    assert ai_summary.generate_summary(_context()) == "LLM generated summary"


def test_fallback_used_when_api_call_fails(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fail(prompt, key):
        raise RuntimeError("API unavailable")

    monkeypatch.setattr(ai_summary, "_call_llm", fail)

    assert "Rahim Uddin" in ai_summary.generate_summary(_context())


def test_empty_llm_result_uses_fallback(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(ai_summary, "_call_llm", lambda prompt, key: "   ")

    assert "Rahim Uddin" in ai_summary.generate_summary(_context())


def test_prompt_contains_applicant_and_items(monkeypatch):
    seen = {}

    def capture(prompt, key):
        seen["prompt"] = prompt
        return "ok"

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(ai_summary, "_call_llm", capture)

    ai_summary.generate_summary(_context())

    assert "Applicant: Rahim Uddin" in seen["prompt"]
    assert "Application fee (1,500.00)" in seen["prompt"]


def test_build_context_adds_summary(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    context = services.build_context(json.loads(json.dumps(SAMPLE)))

    assert context["summary"]
    assert "Rahim Uddin" in context["summary"]


def test_summary_is_rendered_in_docx(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(services, "OUTPUT_DIR", tmp_path)
    context = services.build_context(json.loads(json.dumps(SAMPLE)))

    docx_path = services.render_document(context)

    with zipfile.ZipFile(docx_path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    text = re.sub(r"<[^>]+>", "", xml)
    assert "Summary" in text
    assert "Rahim Uddin submitted" in text
