"""The LangGraph workflow runs a listing end to end, and stops cleanly when something is wrong."""
import json

from src.agents import market, pricing
from src.common import data
from src.common.contracts import find_checker_problems
from src.common.data import load_tables
from src.common.state import State, new_state
from src.graph import run
from src.graph.build_graph import build_graph, run_listing

DEMO_ID = 31630602  # one of the 20 demo listings


def test_state_keys_match_the_list_langgraph_uses():
    assert set(new_state(DEMO_ID)) == set(State.__annotations__)


def test_one_listing_runs_end_to_end():
    state = run_listing(DEMO_ID)
    assert state["listing"]["id"] == DEMO_ID
    assert find_checker_problems(state["checker"]) == []
    assert state["checker"]["status"] == "FLAG"       # placeholders carry a flag
    assert len(state["strategy"]["plan"]) == 4
    assert state["errors"] == []


def test_every_demo_listing_runs_without_errors():
    for listing_id in load_tables()["demo_listings"]["listing_id"]:
        state = run_listing(int(listing_id))
        assert state["errors"] == []
        assert state["strategy"] is not None


def test_unknown_listing_stops_with_a_clear_error():
    state = run_listing(-1)
    assert "is not in the sample data" in state["errors"][0]
    assert state["market"] is None       # no agent ran
    assert state["strategy"] is None


def test_a_crashing_agent_does_not_crash_the_run(monkeypatch):
    def broken(state):
        raise RuntimeError("model call timed out")
    monkeypatch.setattr(pricing, "run", broken)

    state = run_listing(DEMO_ID)
    assert "pricing agent failed" in state["errors"][0]
    assert state["market"] is not None           # the agent before it still ran
    assert state["reviews"] is not None          # the agents after it still ran
    assert state["checker"]["status"] == "FAIL"  # the checker sees the missing result
    assert state["strategy"] is None             # a FAIL stops the run before the plan


def test_checker_fail_stops_before_the_strategy_agent(monkeypatch):
    monkeypatch.setattr(market, "run", lambda state: {"agent": "market"})  # a result that breaks the contract
    state = run_listing(DEMO_ID)
    assert state["checker"]["status"] == "FAIL"
    assert state["strategy"] is None


def test_graph_has_every_step():
    names = set(build_graph().get_graph().nodes)
    for name in ["load_listing", "market_agent", "pricing_agent", "reviews_agent",
                 "investment_agent", "checker_agent", "strategy_agent"]:
        assert name in names


def test_final_state_can_be_saved_as_json():
    state = run.to_plain(run_listing(DEMO_ID))
    assert state["listing"]["bathrooms"] is None             # missing value: NaN became null
    assert json.loads(json.dumps(state))["listing_id"] == DEMO_ID


def test_run_command_prints_one_combined_result(monkeypatch, capsys):
    monkeypatch.setenv("AIRBNB360_DATA", "sample")  # the command sets this variable. monkeypatch restores it after.
    run.main([str(DEMO_ID)])
    printed = capsys.readouterr().out
    assert "--- checker: FLAG" in printed
    assert "--- combined plan" in printed


def test_data_source_follows_the_environment_variable(monkeypatch):
    monkeypatch.delenv("AIRBNB360_DATA", raising=False)
    assert data.default_source() == "sample"
    monkeypatch.setenv("AIRBNB360_DATA", "curated")
    assert data.default_source() == "curated"
