"""One-time, opt-in repair of bad rows in the legacy documents database.

The production data was written by the buggy code we fixed in Part 2, so the
copy in ``sample_data/legacy_documents.db`` still contains:

1. ``applicant_name`` and ``file_path`` swapped (BUG-6).
2. ``output/.docx`` paths for Bangla names (BUG-7).
3. Float artifacts such as ``0.30000000000000004`` in ``total_amount`` (BUG-U3).

This script is **not** run at startup. By default it only prints what it would
change (dry-run). Pass ``--apply`` to write the fixes; a timestamped backup is
made first. Running it twice is safe because every fix is idempotent.

Usage:
    python -m scripts.repair_legacy_data
    python -m scripts.repair_legacy_data --apply
    python -m scripts.repair_legacy_data --db sample_data/legacy_documents.db --apply
"""

import argparse
import re
import shutil
import sqlite3
import unicodedata
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "documents.db"


def _looks_like_path(value):
    # BONUS-3: the swapped rows put a ``.docx`` path in the name column, so this
    # is the signal used to detect (and only then reverse) the swap.
    return bool(value) and (
        value.lower().endswith(".docx") or "/" in value or "\\" in value
    )


def _safe_name(name, fallback):
    # BONUS-3: keep Unicode letters *and combining marks* so Bangla conjuncts
    # (e.g. রহিম) are preserved instead of being split by underscores.
    cleaned = "".join(
        char
        if char.isalnum() or char == "_" or unicodedata.category(char).startswith("M")
        else "_"
        for char in (name or "").strip()
    )
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or fallback


def _plan_row(row):
    """Return the corrected fields for one row, or {} when it is already good."""
    name = (row["applicant_name"] or "").strip()
    path = (row["file_path"] or "").strip()
    changes = {}

    if _looks_like_path(name) and not _looks_like_path(path):
        name, path = path, name
        changes["applicant_name"] = name
        changes["file_path"] = path

    # BONUS-3: the ASCII-only filename rule turned a Bangla name into
    # "output/.docx". Rebuild a deterministic, Unicode-preserving path.
    file_part = Path(path)
    if file_part.name in {"", ".docx"}:
        folder = "output" if str(file_part.parent) in {"", "."} else file_part.parent.as_posix()
        path = f"{folder}/{_safe_name(name, 'document')}_{row['id']}.docx"
        changes["file_path"] = path

    # BONUS-3: round float artifacts to the two decimals money should have.
    total = row["total_amount"]
    rounded = float(Decimal(str(total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if rounded != total:
        changes["total_amount"] = rounded

    return changes


def find_issues(db_path=DEFAULT_DB):
    """Return ``[(row, changes), ...]`` for rows the repair would change."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, applicant_name, file_path, total_amount FROM documents ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    issues = []
    for row in rows:
        changes = _plan_row(row)
        if changes:
            issues.append((dict(row), changes))
    return issues


def repair_database(db_path=DEFAULT_DB, apply=False, backup=True):
    """Dry-run by default; with ``apply=True`` write the changes and back up."""
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(db_path)

    issues = find_issues(db_path)
    if not apply or not issues:
        return issues

    if backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(db_path, db_path.with_name(f"{db_path.name}.bak-{stamp}"))

    conn = sqlite3.connect(db_path)
    try:
        with conn:
            for row, changes in issues:
                assignments = ", ".join(f"{column} = ?" for column in changes)
                conn.execute(
                    f"UPDATE documents SET {assignments} WHERE id = ?",
                    (*changes.values(), row["id"]),
                )
    finally:
        conn.close()
    return issues


def main(argv=None):
    parser = argparse.ArgumentParser(description="Repair bad rows in the legacy documents database.")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Database file to inspect/repair.")
    parser.add_argument("--apply", action="store_true", help="Write the changes (default: dry-run).")
    parser.add_argument("--no-backup", action="store_true", help="Do not create a .bak file.")
    args = parser.parse_args(argv)

    issues = repair_database(args.db, apply=args.apply, backup=not args.no_backup)
    if not issues:
        print("No legacy data issues found.")
        return 0

    verb = "Repaired" if args.apply else "Would repair"
    print(f"{verb} {len(issues)} row(s) in {args.db}:")
    for row, changes in issues:
        print(f"  id={row['id']}: {changes}")
    if args.apply and not args.no_backup:
        print("A timestamped .bak file was created next to the database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
