import pytest


@pytest.fixture(autouse=True)
def _never_use_a_real_api_key(monkeypatch):
    # BONUS-2: even if a developer's .env has a real key, tests must never call
    # the network. Individual tests may still set their own fake key.
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
