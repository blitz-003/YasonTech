import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
LEGACY_DB = ROOT / "sample_data" / "legacy_documents.db"


def test_monthly_report_after_legacy_migration(tmp_path):
    db_file = tmp_path / "legacy.db"
    shutil.copyfile(LEGACY_DB, db_file)
    db.init_db(db_file)
    db.save_document(
        "New Applicant", "n.docx", 100.25, application_date="2026-12-15", db_path=db_file
    )

    report = db.monthly_report(2026, db_path=db_file)
    assert len(report) == 12
    by_month = {row["month"]: row for row in report}

    assert by_month["2026-01"]["document_count"] == 0
    assert by_month["2026-01"]["total_amount"] == 0
    assert by_month["2026-10"]["document_count"] == 2
    assert by_month["2026-10"]["total_amount"] == 5800.5
    assert by_month["2026-11"]["document_count"] == 3
    assert by_month["2026-11"]["total_amount"] == 5100.3
    assert by_month["2026-12"]["document_count"] == 2
    assert by_month["2026-12"]["total_amount"] == 3300.25


def test_monthly_report_endpoint(tmp_path, monkeypatch):
    db_file = tmp_path / "reports.db"
    db.init_db(db_file)
    db.save_document("A", "a.docx", 100, application_date="2026-03-10", db_path=db_file)
    db.save_document("B", "b.docx", 50.5, application_date="2026-03-20", db_path=db_file)
    monkeypatch.setattr(db, "DB_PATH", db_file)

    response = TestClient(app).get("/reports/monthly", params={"year": 2026})
    assert response.status_code == 200
    report = response.json()
    assert len(report) == 12
    assert report[2] == {"month": "2026-03", "document_count": 2, "total_amount": 150.5}
