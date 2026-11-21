"""Ensure weekly reports contain only explicitly approved, non-placeholder runs."""
import json

import pytest

from workflows.report_store import build_approval, load_approvals, save_approval


def state():
    agents = {name: {"flags": [], "evidence": []} for name in
              ("market", "pricing", "reviews", "investment")}
    return dict(agents, listing_id=31630602, snapshot_id="2026-09-19",
                listing={"name": "Demo listing"}, checker={"status": "FLAG", "trace": ["FLAG reviewed"],
                "held_items": [], "invalid_sources": []},
                strategy={"plan": ["Review registration manually."], "used_agents": ["investment"]},
                errors=[])


def test_approved_report_contains_only_approved_plan(tmp_path):
    path = save_approval(state(), tmp_path)
    assert path.is_file()
    data = json.loads(path.read_text())
    assert data["approval_status"] == "human_approved"
    assert data["approved_recommendations"] == ["Review registration manually."]
    assert len(load_approvals(tmp_path)) == 1


def test_fail_checker_or_placeholders_cannot_approve():
    bad = state()
    bad["checker"]["status"] = "FAIL"
    with pytest.raises(ValueError):
        build_approval(bad)
    bad = state()
    bad["reviews"]["flags"] = ["placeholder"]
    with pytest.raises(ValueError):
        build_approval(bad)


def test_unapproved_and_corrupt_json_ignored(tmp_path):
    (tmp_path / "a.json").write_text('{"approval_status":"draft"}')
    (tmp_path / "bad.json").write_text('{')
    assert load_approvals(tmp_path) == []
