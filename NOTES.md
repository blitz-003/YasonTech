# NOTES — How a `/generate` request works

1. `POST /generate` receives JSON, and FastAPI validates it against `ApplicationRequest` (`app/models.py`), so missing required fields are rejected before any work happens.
2. `generate()` in `app/main.py` turns the request into a plain dict and calls `services.build_context()`.
3. `build_context()` normalizes the applicant name/address/date, formats each item's amount, calculates the total, and builds the `docxtpl` context (including `items`, `total`, `total_display`, `item_count`).
4. `services.render_document()` opens `templates/application_template.docx` with `DocxTemplate`, renders the context, and saves the result under `output/` using a filename derived from the applicant name. It returns the file path.
5. Back in `generate()`, `db.save_document()` inserts `applicant_name`, `file_path`, `total_amount` and `created_at` into SQLite (`documents.db`) and returns the new row id.
6. The endpoint responds with `{id, file_path, total_display}`. The Word file and the database row now both exist.

## Risky parts of the existing design

- `build_context(data, context={})` uses a **mutable default argument**, so data from one request (e.g. `remarks`) leaks into the next applicant's document.
- The output filename is derived only from the applicant name; non-ASCII names collapse to an empty name, so documents silently overwrite each other.
- `application_date` is a free string with no validation, and money values/`items` are not validated, so bad input can raise a `ValueError` → HTTP 500.
- `save_document()` writes the DB row **after** the file is written, with no transaction/cleanup; a DB failure leaves an orphan file, and there is no guarantee the two stay consistent.
- `search_documents()` builds SQL with an f-string, which is a SQL-injection risk.
- The production/legacy schema has no `application_date` column, so a migration is required before reports can work.
- Money is stored as SQLite `REAL` (binary float), which produces values like `0.30000000000000004`; totals should be computed/rounded safely.
- The document is written before the database id exists, so two applicants with the same/similar name can overwrite the same file.
