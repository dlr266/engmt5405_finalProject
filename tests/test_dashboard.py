"""The dashboard opens, runs every agent and the checker for a demo listing, and shows each panel. Owner: Ziling Yan.

Uses Streamlit's built-in test runner, so no browser is needed. Saved runs go to a temporary folder.
"""
from pathlib import Path

import pytest

DASHBOARD = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"
PANELS = ["Market intelligence", "Guest reviews", "Dynamic pricing", "Investment & compliance",
          "Independent checker", "Combined plan and human approval"]


@pytest.fixture
def app(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("AIRBNB360_SAVED_RUN_DIR", str(tmp_path))
    return AppTest.from_file(str(DASHBOARD), default_timeout=120)


def test_dashboard_opens_without_an_error(app):
    app.run()
    assert not app.exception
    assert "Run analysis" in [button.label for button in app.button]


def test_run_analysis_shows_every_agent_and_the_checker(app):
    app.run()
    next(button for button in app.button if button.label == "Run analysis").click().run()
    assert not app.exception
    assert not [error.value for error in app.error]
    headers = [header.value for header in app.subheader]
    for panel in PANELS:
        assert panel in headers
