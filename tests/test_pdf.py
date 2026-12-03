import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import services
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
CLIENT = TestClient(app)


def test_convert_to_pdf_returns_none_when_libreoffice_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(services, "_find_soffice", lambda: None)
    docx = tmp_path / "doc.docx"
    docx.write_bytes(b"PK-test")

    assert services.convert_to_pdf(docx) is None


def test_convert_to_pdf_invokes_soffice_and_returns_pdf(monkeypatch, tmp_path):
    docx = tmp_path / "doc.docx"
    docx.write_bytes(b"PK-test")
    calls = {}

    def fake_run(args, check, capture_output):
        calls["args"] = args
        calls["check"] = check
        outdir = Path(args[args.index("--outdir") + 1])
        (outdir / "doc.pdf").write_bytes(b"%PDF-1.4 test")

    monkeypatch.setattr(services, "_find_soffice", lambda: "soffice")
    monkeypatch.setattr(services.subprocess, "run", fake_run)

    pdf_path = services.convert_to_pdf(docx)

    assert pdf_path == tmp_path / "doc.pdf"
    assert pdf_path.read_bytes().startswith(b"%PDF")
    assert calls["args"][0] == "soffice"
    assert "--convert-to" in calls["args"]
    assert "pdf" in calls["args"]
    assert calls["check"] is True


def test_convert_to_pdf_returns_none_when_conversion_fails(monkeypatch, tmp_path):
    docx = tmp_path / "doc.docx"
    docx.write_bytes(b"PK-test")

    def fail(*args, **kwargs):
        raise services.subprocess.CalledProcessError(1, "soffice")

    monkeypatch.setattr(services, "_find_soffice", lambda: "soffice")
    monkeypatch.setattr(services.subprocess, "run", fail)

    assert services.convert_to_pdf(docx) is None


def test_generate_returns_pdf_path(monkeypatch, tmp_path):
    sample = json.loads(
        (ROOT / "sample_data" / "request_basic.json").read_text(encoding="utf-8")
    )
    fake_docx = tmp_path / "out.docx"
    fake_docx.write_bytes(b"PK-test")
    fake_pdf = tmp_path / "out.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 test")

    monkeypatch.setattr("app.main.render_document", lambda _context: fake_docx)
    monkeypatch.setattr("app.main.convert_to_pdf", lambda _path: fake_pdf)
    monkeypatch.setattr("app.main.db.save_document", lambda *args, **kwargs: 123)

    response = CLIENT.post("/generate", json=sample)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 123
    assert body["pdf_path"] == str(fake_pdf)


@pytest.mark.skipif(services._find_soffice() is None, reason="LibreOffice not installed")
def test_generate_pdf_with_real_libreoffice(monkeypatch, tmp_path):
    sample = json.loads(
        (ROOT / "sample_data" / "request_bangla_name.json").read_text(encoding="utf-8")
    )

    monkeypatch.setattr(services, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr("app.main.db.save_document", lambda *args, **kwargs: 1)

    response = CLIENT.post("/generate", json=sample)

    assert response.status_code == 200
    pdf_path = Path(response.json()["pdf_path"])
    assert pdf_path.is_file()
    assert pdf_path.read_bytes().startswith(b"%PDF")
