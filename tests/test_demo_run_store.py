"""Offline persistence test for saved dashboard runs."""
from workflows.demo_run_store import load_demo_run, save_demo_run


def test_round_trip(tmp_path):
    state = {"listing_id": 31630602, "listing": {"name": "Demo"}, "strategy": {"plan": ["Review"]}}
    save_demo_run(state, tmp_path)
    assert load_demo_run(31630602, tmp_path) == state
    assert load_demo_run(123456, tmp_path) is None
