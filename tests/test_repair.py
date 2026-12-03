import shutil
import sqlite3
from pathlib import Path

from scripts import repair_legacy_data as repair

ROOT = Path(__file__).resolve().parent.parent
LEGACY_DB = ROOT / "sample_data" / "legacy_documents.db"


def _copy_legacy(tmp_path):
    db_file = tmp_path / "legacy.db"
    shutil.copyfile(LEGACY_DB, db_file)
    return db_file


def _rows(db_file):
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    try:
        return {
            row["id"]: dict(row)
            for row in conn.execute(
                "SELECT id, applicant_name, file_path, total_amount FROM documents"
            )
        }
    finally:
        conn.close()


def test_find_issues_detects_swapped_fields_bangla_path_and_float(tmp_path):
    issues = repair.find_issues(_copy_legacy(tmp_path))
    by_id = {row["id"]: changes for row, changes in issues}

    assert by_id[1] == {
        "applicant_name": "Tanvir Ahmed",
        "file_path": "output/Tanvir_Ahmed.docx",
    }
    assert by_id[4]["applicant_name"] == "রহিম উদ্দিন"
    assert by_id[4]["file_path"].startswith("output/রহিম_উদ্দিন_")
    assert by_id[4]["file_path"].endswith(".docx")
    assert by_id[5]["total_amount"] == 0.3


def test_dry_run_does_not_change_the_database(tmp_path):
    db_file = _copy_legacy(tmp_path)
    before = _rows(db_file)

    repair.repair_database(db_file, apply=False)

    assert _rows(db_file) == before


def test_apply_repairs_rows_and_creates_a_backup(tmp_path):
    db_file = _copy_legacy(tmp_path)

    issues = repair.repair_database(db_file, apply=True)

    assert len(issues) == 6
    rows = _rows(db_file)
    assert rows[1]["applicant_name"] == "Tanvir Ahmed"
    assert rows[1]["file_path"] == "output/Tanvir_Ahmed.docx"
    assert rows[4]["applicant_name"] == "রহিম উদ্দিন"
    assert rows[4]["file_path"].startswith("output/রহিম_উদ্দিন_")
    assert rows[5]["total_amount"] == 0.3
    assert list(tmp_path.glob("legacy.db.bak-*"))


def test_repair_is_idempotent(tmp_path):
    db_file = _copy_legacy(tmp_path)

    repair.repair_database(db_file, apply=True)
    assert repair.repair_database(db_file, apply=True) == []
