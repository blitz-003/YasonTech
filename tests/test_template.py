"""Checks that every variable used in the Word template is provided by build_context."""

import copy
import re
import zipfile
from pathlib import Path

from app.services import TEMPLATE_PATH, build_context

SAMPLE = {
    "applicant_name": "Rahim Uddin",
    "address": "Dhaka",
    "application_date": "2026-12-03",
    "is_priority": True,
    "remarks": "Test remark",
    "reference_number": "YASS-1",
    "currency": "BDT",
    "items": [{"description": "Fee", "amount": 100}],
}


def _template_variables():
    with zipfile.ZipFile(Path(TEMPLATE_PATH)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    text = re.sub(r"<[^>]+>", "", xml)
    return set(re.findall(r"\{\{\s*([\w\.]+)\s*\}\}", text))


def test_every_template_variable_exists_in_context():
    ctx = build_context(copy.deepcopy(SAMPLE))
    item_keys = set(ctx["items"][0].keys())
    missing = []
    for var in _template_variables():
        if var.startswith("item."):
            if var.split(".", 1)[1] not in item_keys:
                missing.append(var)
        elif var not in ctx:
            missing.append(var)
    assert not missing, f"Template uses variables that the code never provides: {missing}"


def test_reference_line_only_appears_when_provided(tmp_path):
    from docxtpl import DocxTemplate

    def rendered_text(data):
        doc = DocxTemplate(str(TEMPLATE_PATH))
        doc.render(build_context(copy.deepcopy(data)))
        out = tmp_path / "rendered.docx"
        doc.save(str(out))
        with zipfile.ZipFile(out) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        return re.sub(r"<[^>]+>", "", xml)

    with_reference = copy.deepcopy(SAMPLE)
    assert "Reference No: YASS-1" in rendered_text(with_reference)

    without_reference = copy.deepcopy(SAMPLE)
    without_reference.pop("reference_number")
    assert "Reference No:" not in rendered_text(without_reference)
