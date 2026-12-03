"""Builds the template context and renders the Word document."""

import os
import shutil
import subprocess
from pathlib import Path

from docxtpl import DocxTemplate

from app.ai_summary import generate_summary
from app.utils import calculate_total, format_amount, format_date, safe_filename

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = BASE_DIR / "templates" / "application_template.docx"
OUTPUT_DIR = BASE_DIR / "output"


def build_context(data, context=None):
    # NOTE: written in a hurry by the previous developer
    # BUG-U1: the default context={} was shared between requests, so remarks (and
    # other keys) from one applicant leaked into the next applicant's document.
    # FIX: create a fresh context dict for every call.
    if context is None:
        context = {}
    context["applicant_name"] = data["applicant_name"].strip()
    # FEAT-1: optional reference number. Keep the key always present, but set it
    # to None when not supplied so the template can hide the whole line.
    reference_number = data.get("reference_number")
    context["reference_number"] = reference_number.strip() if reference_number else None
    # FEAT-2: optional currency prefix for every amount. The request model
    # supplies "BDT" by default; direct callers that omit it get no prefix.
    currency = (data.get("currency") or "").strip().upper()
    # BUG-5: address is optional and can be None, so None.strip() raised AttributeError.
    # FIX: treat a missing/None address as an empty string.
    context["address"] = (data.get("address") or "").strip()
    context["application_date"] = format_date(data["application_date"])
    if data["is_priority"] == True:
        context["is_priority"] = True
    else:
        context["is_priority"] = False
    if data.get("remarks"):
        context["remarks"] = data["remarks"]
    items = []
    for item in data["items"]:
        new_item = {}
        new_item["description"] = item["description"]
        new_item["amount"] = item["amount"]
        new_item["amount_display"] = format_amount(item["amount"], currency)
        items.append(new_item)
    context["items"] = items
    total = calculate_total(data["items"])
    context["total"] = total
    context["total_display"] = format_amount(total, currency)
    context["item_count"] = len(data["items"])
    # BONUS-2: add the optional LLM summary. Without OPENAI_API_KEY it uses a
    # local fallback, so the service still works offline.
    context["summary"] = generate_summary(context)
    return context


def render_document(context):
    """Fill the Word template and save it in the output folder. Returns the path."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    doc = DocxTemplate(str(TEMPLATE_PATH))
    doc.render(context)
    out_path = OUTPUT_DIR / safe_filename(context["applicant_name"])
    doc.save(str(out_path))
    return out_path


def _find_soffice():
    """Return the LibreOffice executable path, or None if it is not installed."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        return soffice
    # FEAT-6: the Windows installer does not add LibreOffice to PATH, so also
    # look in its standard install folders before giving up.
    candidates = (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LibreOffice" / "program" / "soffice.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "LibreOffice" / "program" / "soffice.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def convert_to_pdf(docx_path):
    """Convert a .docx file to PDF with LibreOffice (if installed). Returns the PDF path or None."""
    soffice = _find_soffice()
    if not soffice:
        return None
    # FEAT-6: a failed conversion must never break DOCX generation, so a
    # missing/broken LibreOffice just yields no PDF instead of an exception.
    try:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(Path(docx_path).parent), str(docx_path)],
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    pdf_path = Path(docx_path).with_suffix(".pdf")
    return pdf_path if pdf_path.exists() else None
