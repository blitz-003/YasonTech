from app import db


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
