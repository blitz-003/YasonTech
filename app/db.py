"""Very small SQLite layer that keeps a record of every generated document."""

import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "documents.db"


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=None):
    conn = get_connection(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            applicant_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            total_amount REAL NOT NULL,
            created_at TEXT NOT NULL,
            application_date TEXT
        )
        """
    )
    # FEAT-4a: upgrade old databases in place. Adding the column keeps every
    # existing row; backfill it from the date part of created_at.
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(documents)")}
    if "application_date" not in columns:
        conn.execute("ALTER TABLE documents ADD COLUMN application_date TEXT")
    conn.execute(
        "UPDATE documents SET application_date = substr(created_at, 1, 10) "
        "WHERE application_date IS NULL"
    )
    conn.commit()
    conn.close()


def save_document(applicant_name, file_path, total_amount, application_date=None, db_path=None):
    """Insert a record and return its new id."""
    conn = get_connection(db_path)
    # FEAT-4a: store the ISO application date so reports can group by month.
    application_date = application_date or datetime.now().date().isoformat()
    # BUG-6: values were inserted as (file_path, applicant_name, ...) while the
    # columns are (applicant_name, file_path, ...), so /documents showed the
    # applicant name and the file path swapped.
    # FIX: pass the arguments in the same order as the INSERT columns.
    cur = conn.execute(
        "INSERT INTO documents "
        "(applicant_name, file_path, total_amount, created_at, application_date) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            applicant_name,
            file_path,
            total_amount,
            datetime.now().isoformat(),
            application_date,
        ),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def list_documents(db_path=None):
    """Return all document records, newest first."""
    conn = get_connection(db_path)
    rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def search_documents(name, db_path=None):
    """Return records whose applicant name contains `name` (case-insensitive)."""
    conn = get_connection(db_path)
    # BUG-U2: `name` was interpolated directly into the SQL string, so a quote
    # could change the WHERE clause (SQL injection).
    # FIX: bind the search value as a parameter and build the LIKE pattern here.
    query = "SELECT * FROM documents WHERE applicant_name LIKE ? ORDER BY id DESC"
    rows = conn.execute(query, (f"%{name}%",)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_document(doc_id, db_path=None):
    conn = get_connection(db_path)
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def monthly_report(year, db_path=None):
    """Return document count and total per month for `year` (all 12 months)."""
    # FEAT-4b: generate the 12 months and aggregate with SQL, not a Python loop.
    conn = get_connection(db_path)
    rows = conn.execute(
        """
        WITH RECURSIVE months(m) AS (
            SELECT 1
            UNION ALL
            SELECT m + 1 FROM months WHERE m < 12
        )
        SELECT printf('%s-%02d', ?, m) AS month,
               COUNT(d.id) AS document_count,
               ROUND(COALESCE(SUM(d.total_amount), 0), 2) AS total_amount
        FROM months
        LEFT JOIN documents d
          ON substr(d.application_date, 1, 4) = ?
         AND CAST(substr(d.application_date, 6, 2) AS INTEGER) = m
        GROUP BY m
        ORDER BY m
        """,
        (str(year), str(year)),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
