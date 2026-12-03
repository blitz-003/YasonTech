"""Helper functions used when building application documents."""

import re
import uuid
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal


def calculate_total(items):
    """Return the sum of all item amounts."""
    # BUG-2: range(len(items) - 1) skipped the last item, so the total was too small.
    # FIX: iterate over every item in the list.
    # BUG-U3: plain float addition stored values like 0.30000000000000004 in the DB.
    # FIX: add money with Decimal and round the result to 2 decimal places.
    total = sum((Decimal(str(item["amount"])) for item in items), Decimal("0"))
    return float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def format_amount(amount, currency=None):
    """Format a money amount for display, e.g. 1500.5 -> '1,500.50'."""
    # BUG-3: int(amount) truncated the paisa, so 2500.50 was shown as "2,500".
    # FIX: keep thousands separators and always show exactly 2 decimal places.
    display = f"{amount:,.2f}"
    # FEAT-2: optional currency prefix, e.g. "BDT 1,500.00".
    return f"{currency} {display}" if currency else display


def format_date(date_string):
    """Convert '2026-12-03' (ISO) to '03/12/2026' (DD/MM/YYYY)."""
    # BUG-4: %M is the minute, not the month, so the document showed 03/00/2026.
    # FIX: use %m (month) in the output format.
    d = datetime.strptime(date_string, "%Y-%m-%d")
    return d.strftime("%d/%m/%Y")


def safe_filename(applicant_name):
    """Build a safe, unique .docx file name from the applicant's name."""
    # BUG-7: the regex only allowed ASCII characters, so Bangla names became
    # ".docx" and every such document silently overwrote the previous one.
    # FIX: keep Unicode word characters, fall back to "document" if nothing is
    # left, and append a short unique suffix so names can never collide.
    name = re.sub(r"[^\w]+", "_", applicant_name or "", flags=re.UNICODE).strip("_")
    if not name:
        name = "document"
    return f"{name}_{uuid.uuid4().hex[:8]}.docx"
