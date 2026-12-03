import shutil
import sqlite3
from pathlib import Path

from app import db

LEGACY_DB = Path(__file__).resolve().parent.parent / "sample_data" / "legacy_documents.db"


def test_saved_record_has_correct_fields(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    doc_id = db.save_document("Rahim Uddin", "output/Rahim_Uddin.docx", 400.0, db_path=db_file)

    record = db.get_document(doc_id, db_path=db_file)
    assert record["applicant_name"] == "Rahim Uddin"
    assert record["file_path"] == "output/Rahim_Uddin.docx"
    assert record["total_amount"] == 400.0


def test_list_documents_newest_first(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("First", "a.docx", 1, db_path=db_file)
    db.save_document("Second", "b.docx", 2, db_path=db_file)

    records = db.list_documents(db_path=db_file)
    assert [r["applicant_name"] for r in records] == ["Second", "First"]


def test_search_documents_matches_name_and_is_not_injectable(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("Rahim Uddin", "a.docx", 1, db_path=db_file)
    db.save_document("Karim Hossain", "b.docx", 2, db_path=db_file)

    assert [r["applicant_name"] for r in db.search_documents("rahim", db_path=db_file)] == [
        "Rahim Uddin"
    ]

    # A quote in the search term must be treated as text, never as SQL.
    assert db.search_documents("' OR '1'='1", db_path=db_file) == []


def test_save_document_stores_application_date(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    doc_id = db.save_document(
        "Rahim Uddin", "a.docx", 1, application_date="2026-12-02", db_path=db_file
    )
    assert db.get_document(doc_id, db_path=db_file)["application_date"] == "2026-12-02"


def test_init_db_migrates_legacy_schema_without_losing_rows(tmp_path):
    db_file = tmp_path / "legacy.db"
    shutil.copyfile(LEGACY_DB, db_file)

    before = sqlite3.connect(db_file).execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    db.init_db(db_file)
    db.init_db(db_file)  # idempotent

    conn = sqlite3.connect(db_file)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(documents)")]
    after = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    first = conn.execute(
        "SELECT created_at, application_date FROM documents ORDER BY id LIMIT 1"
    ).fetchone()

    assert "application_date" in columns
    assert after == before
    assert first[1] == first[0][:10]
