import copy
import json
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parent.parent
CLIENT = TestClient(app)
VALID = json.loads((ROOT / "sample_data" / "request_basic.json").read_text(encoding="utf-8"))


def _post(**overrides):
    payload = copy.deepcopy(VALID)
    payload.update(overrides)
    return CLIENT.post("/generate", json=payload)


def test_empty_items_returns_422():
    assert _post(items=[]).status_code == 422


def test_non_positive_amounts_return_422():
    for amount in (0, -500):
        payload = copy.deepcopy(VALID)
        payload["items"][0]["amount"] = amount
        assert CLIENT.post("/generate", json=payload).status_code == 422


def test_invalid_date_returns_422():
    assert _post(application_date="2026-02-30").status_code == 422
    assert _post(application_date="2026/12/03").status_code == 422


def test_future_date_returns_422():
    future = (date.today() + timedelta(days=1)).isoformat()
    assert _post(application_date=future).status_code == 422


def test_sample_invalid_request_returns_422():
    payload = json.loads((ROOT / "sample_data" / "request_invalid.json").read_text(encoding="utf-8"))
    response = CLIENT.post("/generate", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]
