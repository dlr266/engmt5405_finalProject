"""The LLM helper works offline, so tests never need a key or cost money."""
from src.common import llm


def test_fake_mode_returns_the_fake_reply(monkeypatch):
    monkeypatch.setenv("AIRBNB360_LLM_MODE", "fake")
    assert llm.ask_llm("Any question", fake_reply="noise") == "noise"


def test_mode_is_fake_without_a_key(monkeypatch):
    monkeypatch.delenv("AIRBNB360_LLM_MODE", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.get_mode() == "fake"


def test_mode_is_live_with_a_key(monkeypatch):
    monkeypatch.delenv("AIRBNB360_LLM_MODE", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    assert llm.get_mode() == "live"


def test_live_mode_uses_a_cached_answer(monkeypatch, tmp_path):
    """A saved answer is returned without calling the API."""
    import hashlib
    import json

    monkeypatch.setenv("AIRBNB360_LLM_MODE", "live")
    monkeypatch.setattr(llm, "CACHE_FOLDER", tmp_path)
    model = llm.load_settings()["llm"]["model"]
    key = hashlib.sha256(json.dumps([model, "", "What is 2 + 2?"]).encode("utf-8")).hexdigest()
    (tmp_path / (key + ".json")).write_text(json.dumps({"prompt": "What is 2 + 2?", "reply": "4"}))

    assert llm.ask_llm("What is 2 + 2?") == "4"


def test_tests_stay_in_fake_mode_even_when_a_key_is_set(monkeypatch):
    """tests/conftest.py forces fake mode, so a key in .env cannot make the tests call the paid API."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    assert llm.get_mode() == "fake"
