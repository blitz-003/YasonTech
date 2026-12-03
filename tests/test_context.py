import copy

from app.models import ApplicationRequest
from app.services import build_context

BASIC = {
    "applicant_name": "  Rahim Uddin ",
    "address": "House 12, Road 5, Dhanmondi, Dhaka",
    "application_date": "2026-12-03",
    "is_priority": True,
    "remarks": None,
    "items": [
        {"description": "Application fee", "amount": 1500},
        {"description": "Document verification", "amount": 2500.5},
        {"description": "Courier", "amount": 300},
    ],
}


def test_context_basic_values():
    ctx = build_context(copy.deepcopy(BASIC))
    assert ctx["applicant_name"] == "Rahim Uddin"
    assert ctx["application_date"] == "03/12/2026"
    assert ctx["is_priority"] is True
    assert ctx["item_count"] == 3
    assert ctx["total"] == 4300.5
    assert ctx["total_display"] == "4,300.50"
    assert ctx["items"][1]["amount_display"] == "2,500.50"


def test_context_without_address_does_not_crash():
    data = copy.deepcopy(BASIC)
    data["address"] = None
    ctx = build_context(data)
    assert ctx["address"] == ""


def test_one_applicant_does_not_affect_the_next():
    # Reported by a user: "My document showed remarks that I never wrote."
    first = copy.deepcopy(BASIC)
    first["remarks"] = "Documents verified by Officer A"
    build_context(first)

    second = copy.deepcopy(BASIC)
    second["applicant_name"] = "Karim Hossain"
    ctx = build_context(second)
    assert not ctx.get("remarks")


def test_reference_number_is_optional():
    with_reference = copy.deepcopy(BASIC)
    with_reference["reference_number"] = "YASS-2026-0142"
    assert build_context(with_reference)["reference_number"] == "YASS-2026-0142"

    without_reference = copy.deepcopy(BASIC)
    assert build_context(without_reference)["reference_number"] is None


def test_currency_prefixes_every_amount():
    data = copy.deepcopy(BASIC)
    data["currency"] = "usd"
    ctx = build_context(data)
    assert ctx["items"][0]["amount_display"] == "USD 1,500.00"
    assert ctx["total_display"] == "USD 4,300.50"


def test_request_model_defaults_currency_to_bdt():
    request = ApplicationRequest(**copy.deepcopy(BASIC))
    assert request.currency == "BDT"
