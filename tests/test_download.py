from fastapi.testclient import TestClient

from app import db
from app.main import app


def test_download_returns_docx(tmp_path, monkeypatch):
    db_file = tmp_path / "docs.db"
    db.init_db(db_file)
    docx = tmp_path / "out.docx"
    docx.write_bytes(b"PK-test")
    doc_id = db.save_document(
        "A", str(docx), 10, application_date="2026-12-01", db_path=db_file
    )
    monkeypatch.setattr(db, "DB_PATH", db_file)

    response = TestClient(app).get(f"/documents/{doc_id}/download")
    assert response.status_code == 200
    assert response.content == b"PK-test"
    assert "wordprocessingml" in response.headers["content-type"]


def test_download_404_for_missing_record(tmp_path, monkeypatch):
    db_file = tmp_path / "docs.db"
    db.init_db(db_file)
    monkeypatch.setattr(db, "DB_PATH", db_file)

    assert TestClient(app).get("/documents/999/download").status_code == 404


def test_download_404_for_missing_file(tmp_path, monkeypatch):
    db_file = tmp_path / "docs.db"
    db.init_db(db_file)
    doc_id = db.save_document(
        "A", str(tmp_path / "gone.docx"), 10, application_date="2026-12-01", db_path=db_file
    )
    monkeypatch.setattr(db, "DB_PATH", db_file)

    assert TestClient(app).get(f"/documents/{doc_id}/download").status_code == 404
