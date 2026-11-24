"""Settings that apply to every test. pytest reads this file by itself. No test needs to import it.

The tests must never call the paid Claude API. Without this file they can:
src/common/llm.py reads the key from a local .env file, and when a key is set it switches to "live" mode.
On a laptop with a key, the tests then sent real requests. With no key (as in CI) they did not.
"""
import pytest


@pytest.fixture(autouse=True)  # autouse: pytest runs this before every test, without being asked
def tests_run_offline(monkeypatch):
    """Force fake mode for the length of one test. monkeypatch puts the old value back afterwards.

    A test that is about live mode still works: it sets the mode itself, after this has run.
    """
    monkeypatch.setenv("AIRBNB360_LLM_MODE", "fake")
