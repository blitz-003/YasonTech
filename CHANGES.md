# CHANGES

This file records every bug fixed and every feature added, with the location,
the root cause, and the fix.

## BUG-2 — Total on the document is too small

- **Where:** `app/utils.py`, `calculate_total()`
- **Why:** The loop used `range(len(items) - 1)`, so the last item was never
  included in the sum. A three-item request only added the first two amounts.
- **How:** Iterate over every item instead of stopping one element early.
- **Test:** `tests/test_utils.py::test_calculate_total_includes_every_item`

## BUG-U3 — Totals stored with float precision artifacts (unreported)

- **Where:** `app/utils.py`, `calculate_total()`
- **Why:** Amounts were added as binary floats, so values such as `0.1 + 0.2`
  produced `0.30000000000000004` and that exact value was written to SQLite.
- **How:** Add the amounts as `Decimal(str(amount))` and quantize the result to
  2 decimal places with `ROUND_HALF_UP`, returning a float for the DB/JSON layer.
- **Test:** `tests/test_utils.py::test_calculate_total_is_exact_for_money`

## BUG-3 — Amounts lose their paisa

- **Where:** `app/utils.py`, `format_amount()`
- **Why:** The value was cast with `int(amount)` before formatting, which
  truncated the fractional part (`2500.50` became `2,500`).
- **How:** Format the original value with `f"{amount:,.2f}"` so the thousands
  separator and the two decimal places are both kept.
- **Test:** `tests/test_utils.py::test_format_amount_keeps_two_decimals`

## BUG-4 — Wrong date on the document

- **Where:** `app/utils.py`, `format_date()`
- **Why:** The output format used `%M`, which is the **minute** in `strftime`,
  not the month. Every date rendered the month as `00` (e.g. `03/00/2026`).
- **How:** Use `%m` (month) in `d.strftime("%d/%m/%Y")`.
- **Test:** `tests/test_utils.py::test_format_date_day_month_year`

## BUG-5 — A request without an address crashes

- **Where:** `app/services.py`, `build_context()`
- **Why:** `address` is optional (`Optional[str]`), but the code called
  `data["address"].strip()` unconditionally, raising `AttributeError` on `None`.
- **How:** Use `(data.get("address") or "").strip()` so a missing address becomes
  an empty string.
- **Test:** `tests/test_context.py::test_context_without_address_does_not_crash`

## BUG-U1 — One applicant's data appears on another document (unreported, dangerous)

- **Where:** `app/services.py`, `build_context()`
- **Why:** The function used a mutable default argument `context={}`. Python
  creates that default dict once, so keys written for one request (for example
  `remarks`) stayed in the dict and were reused for later applicants.
- **How:** Default `context` to `None` and create a new `{}` on every call.
- **Test:** `tests/test_context.py::test_one_applicant_does_not_affect_the_next`

## BUG-6 — Applicant name and file path are mixed up in `/documents`

- **Where:** `app/db.py`, `save_document()`
- **Why:** The `INSERT` columns were `(applicant_name, file_path, ...)` but the
  values were `(file_path, applicant_name, ...)`. Every saved row had the two
  fields swapped, so `/documents` returned the path as the name and vice versa.
- **How:** Insert the arguments in the same order as the columns.
- **Tests:** `tests/test_db.py::test_saved_record_has_correct_fields`,
  `tests/test_db.py::test_list_documents_newest_first`

## BUG-7 — Two applicants with Bangla names overwrite each other

- **Where:** `app/utils.py`, `safe_filename()`
- **Why:** The regex `[^A-Za-z0-9]+` removed every non-ASCII character, so a
  Bangla name produced `.docx`. All such documents used the same path, so the
  second save replaced the first one.
- **How:** Keep Unicode word characters (`\w`), fall back to `document` when the
  name is empty after cleaning, and append a short unique suffix
  (`uuid4().hex[:8]`) so distinct requests never share a file path.
- **Test:** `tests/test_utils.py::test_safe_filename_never_empty_and_unique_for_bangla_names`

## BUG-8 — The Amount column of the fee table is empty

- **Where:** `templates/application_template.docx` (`word/document.xml`)
- **Why:** The template used the misspelled tag `{{ item.amount_dispaly }}`, but
  `build_context()` provides `amount_display`. Jinja rendered the unknown field
  as empty, so the Amount column showed nothing for every item.
- **How:** Rewrote the tag to `{{ item.amount_display }}` inside the `.docx`
  (the rest of the archive is unchanged).
- **Test:** `tests/test_template.py::test_every_template_variable_exists_in_context`

## BUG-U2 — SQL injection in document search (unreported, dangerous)

- **Where:** `app/db.py`, `search_documents()`
- **Why:** The query was built with an f-string
  (`... LIKE '%{name}%'`), so user input could inject SQL and change the query.
- **How:** Use a bound parameter (`WHERE applicant_name LIKE ?`) and pass the
  `%name%` pattern separately, so the value is always treated as data.
- **Test:** `tests/test_db.py::test_search_documents_matches_name_and_is_not_injectable`

## FEAT-1 — Optional reference number

- **Where:** `app/models.py` (`ApplicationRequest`), `app/services.py`
  (`build_context`), `templates/application_template.docx`
- **What:** Added optional `reference_number`. When supplied, the document shows
  `Reference No: <value>` directly under the applicant name. When omitted, the
  template's `{%p if reference_number %}` block removes the whole line, so no
  empty paragraph or `None` appears.
- **Tests:** `tests/test_context.py::test_reference_number_is_optional`,
  `tests/test_template.py::test_reference_line_only_appears_when_provided`

## FEAT-2 — Optional currency on every amount

- **Where:** `app/models.py` (`ApplicationRequest`), `app/utils.py`
  (`format_amount`), `app/services.py` (`build_context`)
- **What:** Added optional `currency` with default `"BDT"` on the request model.
  Every item amount and the total are formatted as `<currency> 1,500.00` (the
  currency code is uppercased). Existing callers/tests that do not pass a
  currency keep the old `1,500.00` output.
- **Tests:** `tests/test_utils.py::test_format_amount_with_currency`,
  `tests/test_context.py::test_currency_prefixes_every_amount`,
  `tests/test_context.py::test_request_model_defaults_currency_to_bdt`

## FEAT-3 — Input validation returns HTTP 422

- **Where:** `app/models.py` (`Item`, `ApplicationRequest`)
- **What:** `items` must contain at least one entry, every `amount` must be a
  finite number greater than 0, and `application_date` must be a real
  `YYYY-MM-DD` date that is not in the future. These are enforced by Pydantic
  before the endpoint runs, so bad input returns HTTP 422 with a clear message
  instead of HTTP 500 or a nonsense document.
- **Tests:** `tests/test_validation.py` (including `request_invalid.json`)

## FEAT-4a — Store `application_date` and migrate the legacy schema

- **Where:** `app/db.py` (`init_db`, `save_document`), `app/main.py` (`generate`)
- **What:** New documents store the ISO `application_date`. On startup,
  `init_db()` checks `PRAGMA table_info`; if the column is missing (old
  production schema) it runs `ALTER TABLE ADD COLUMN`, then backfills every
  existing row with `substr(created_at, 1, 10)`. The migration is idempotent and
  keeps all existing records.
- **Tests:** `tests/test_db.py::test_save_document_stores_application_date`,
  `tests/test_db.py::test_init_db_migrates_legacy_schema_without_losing_rows`

## FEAT-4b — Monthly report with SQL aggregation

- **Where:** `app/db.py` (`monthly_report`), `app/main.py`
  (`GET /reports/monthly`)
- **What:** `GET /reports/monthly?year=YYYY` returns all 12 months with
  `month` (`"2026-11"`), `document_count`, and `total_amount`. A recursive CTE
  builds the 12 months and `COUNT`/`SUM`/`GROUP BY`/`ROUND` do the aggregation in
  SQL; months with no documents return zeros.
- **Tests:** `tests/test_reports.py`

## FEAT-5 — Download a generated document

- **Where:** `app/main.py` (`GET /documents/{id}/download`)
- **What:** Returns the stored `.docx` with `FileResponse`. Returns HTTP 404 when
  the id does not exist or the file is missing.
- **Tests:** `tests/test_download.py`

## FEAT-6 — PDF generated alongside every DOCX

- **Where:** `app/services.py` (`_find_soffice`, `convert_to_pdf`),
  `app/main.py` (`/generate`)
- **What:** After rendering the `.docx`, `/generate` now calls the provided
  LibreOffice `convert_to_pdf()` and returns the resulting `pdf_path` (or
  `null`). Since the Windows LibreOffice installer does not add `soffice` to
  `PATH`, `_find_soffice()` also checks the standard install folders. A missing
  or failing LibreOffice no longer raises: the DOCX is still generated and the
  PDF is simply skipped, so document generation never breaks. No new Python
  dependencies were added.
- **Tests:** `tests/test_pdf.py` (mocked conversion, missing LibreOffice,
  failure fallback, `pdf_path` in the response, and a real LibreOffice
  integration test that skips when `soffice` is unavailable)

## BONUS-3 — Repair the bad rows already in the legacy database

- **Where:** `scripts/repair_legacy_data.py` (one-time, opt-in script)
- **What was wrong in `sample_data/legacy_documents.db`:** the production data
  still carries the effects of the Part 2 bugs:
  1. **All 6 rows have `applicant_name` and `file_path` swapped** (the BUG-6
     bug), e.g. name `output/Tanvir_Ahmed.docx` and path `Tanvir Ahmed`.
  2. **Row 4 lost its Bangla filename**: `output/.docx` for `রহিম উদ্দিন`
     (the BUG-7 bug).
  3. **Row 5 stores a float artifact**, total `0.30000000000000004` instead of
     `0.30` (the BUG-U3 bug).
- **How:** The script detects the unambiguous swap (a `.docx` path in the name
  column), rebuilds empty/Bangla filenames with a Unicode-preserving helper, and
  rounds totals with `Decimal(ROUND_HALF_UP)`. It is **not** run at startup:
  dry-run is the default, `--apply` writes the changes, a timestamped `.bak`
  backup is created first, and a second run is a no-op (idempotent). The
  provided `sample_data` fixture is left untouched.
- **Dry-run result:** `Would repair 6 row(s)` — rows 1–3 and 5–6 swap back to
  the correct name/path, row 4 becomes `output/রহিম_উদ্দিন_4.docx`, row 5 total
  becomes `0.3`.
- **Tests:** `tests/test_repair.py` (issue detection, dry-run leaves the DB
  unchanged, apply fixes fields and creates a backup, second apply is idempotent)

## BONUS-2 — Optional AI summary with an offline fallback

- **Where:** `app/ai_summary.py` (new), `app/services.py` (`build_context`),
  `templates/application_template.docx` (new `Summary` paragraph)
- **What:** Every document now has a short `Summary` paragraph. If
  `OPENAI_API_KEY` is set, a one-paragraph summary is requested from the OpenAI
  chat API using the standard library (`urllib`) with a 10-second timeout, so no
  new package was added. The key is loaded from a **gitignored `.env` file**
  (`.env.example` shows the format) by a small stdlib loader at startup; real
  process environment variables take precedence. `OPENAI_MODEL` is optional
  (default `gpt-4o-mini`). The key is never logged, committed, or written to
  disk.
- **Fallback:** with no key, or if the API errors/times out/returns empty text,
  the service uses a deterministic local sentence built from the applicant
  name, item count, date, total, and priority flag. Generation therefore always
  succeeds offline.
- **Tests:** `tests/test_summary.py` (fallback without a key, LLM result used
  when a key is present, fallback on API failure/empty result, prompt contains
  the applicant and items, `build_context` adds the summary, and the summary is
  rendered into the `.docx`)
