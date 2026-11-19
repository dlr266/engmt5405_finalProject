"""The strategy agent applies its three written rules: checker rule, price conflict rule, order rule."""
from src.common.config import load_settings
from src.common.contracts import ADVISOR_AGENTS, make_checker_result, make_evidence, make_result, make_source
from src.common.state import new_state
from src.graph import strategy
from src.graph.build_graph import run_listing

DEMO_ID = 31630602      # a demo listing with a short-stay price
SNAPSHOT = "2026-09-19"


def make_agent_result(name, price=None, uncertainty="low", snapshot_id=SNAPSHOT):
    """A small valid agent result. Market and pricing carry one price as evidence, under the claim ID in the settings."""
    evidence = []
    if price is not None:
        claim_id = load_settings()["strategy"][name + "_price_claim"]
        source = make_source(snapshot_id, "listings", "price_per_night", [DEMO_ID], "test value")
        evidence.append(make_evidence(claim_id, "A price", price, "USD per night", "observed", source))
    return make_result(name, "Advice from the %s agent." % name, evidence, [], uncertainty, [])


def make_state(market_price=None, pricing_price=None, market_uncertainty="low", pricing_uncertainty="low",
               listing_price=100.0, stay_type="short"):
    """A state as it looks when the strategy agent runs: four agent results and a checker result."""
    state = new_state(DEMO_ID)
    state["listing"] = {"id": DEMO_ID, "price_per_night": listing_price, "stay_type": stay_type}
    state["market"] = make_agent_result("market", market_price, market_uncertainty)
    state["pricing"] = make_agent_result("pricing", pricing_price, pricing_uncertainty)
    state["reviews"] = make_agent_result("reviews")
    state["investment"] = make_agent_result("investment")
    state["checker"] = make_checker_result("PASS", [], [], [])
    return state


# --- settings

def test_settings_name_real_agents():
    settings = load_settings()["strategy"]
    assert sorted(settings["agent_priority"]) == sorted(ADVISOR_AGENTS)
    assert settings["tie_winner"] in ["market", "pricing"]
    assert 0 <= settings["same_price_tolerance"] < 1


# --- rule 3: order

def test_plan_follows_the_order_in_the_settings():
    result = strategy.run(make_state())
    assert result["used_agents"] == load_settings()["strategy"]["agent_priority"]
    assert result["plan"][0] == "Advice from the %s agent." % result["used_agents"][0]
    assert len(result["plan"]) == 4


# --- rule 2: price conflict

def test_no_conflict_when_both_point_the_same_way():
    result = strategy.run(make_state(market_price=130, pricing_price=120))   # both above the listing's 100
    assert result["conflict_rule"] == ""
    assert len(result["plan"]) == 4


def test_no_conflict_when_one_agent_says_keep_the_price():
    result = strategy.run(make_state(market_price=103, pricing_price=80))    # 103 is within 5% of 100
    assert result["conflict_rule"] == ""
    assert len(result["plan"]) == 4


def test_conflict_follows_the_agent_with_lower_uncertainty():
    state = make_state(market_price=80, pricing_price=130, market_uncertainty="high", pricing_uncertainty="low")
    result = strategy.run(state)
    assert "market" not in result["used_agents"]          # market is less sure, so it is set aside
    assert "pricing" in result["used_agents"]
    assert "Advice from the market agent." not in result["plan"]
    assert "Followed: pricing (low uncertainty). Set aside: market (high uncertainty)." in result["conflict_rule"]
    assert "market evidence points to a lower price" in result["conflict_rule"]


def test_conflict_on_a_tie_follows_the_agent_in_the_settings():
    state = make_state(market_price=130, pricing_price=80, market_uncertainty="medium", pricing_uncertainty="medium")
    result = strategy.run(state)
    tie_winner = load_settings()["strategy"]["tie_winner"]   # "market" in the settings file
    loser = "pricing" if tie_winner == "market" else "market"
    assert tie_winner in result["used_agents"]
    assert loser not in result["used_agents"]
    assert len(result["plan"]) == 3
    assert "On a tie, follow %s." % tie_winner in result["conflict_rule"]


def test_price_direction_uses_the_tolerance_band():
    assert strategy.price_direction(106, 100, 0.05) == "higher"
    assert strategy.price_direction(94, 100, 0.05) == "lower"
    assert strategy.price_direction(104, 100, 0.05) == "same"
    assert strategy.price_direction(96, 100, 0.05) == "same"


# --- rule 2: cases where the check cannot be made. Nothing is set aside and the reason is stated.

def test_not_checked_when_the_evidence_is_missing():
    result = strategy.run(make_state(market_price=None, pricing_price=130))
    assert result["conflict_rule"].startswith("Not checked: the market result has no number")
    assert len(result["plan"]) == 4


def test_not_checked_when_the_listing_has_no_price():
    result = strategy.run(make_state(market_price=80, pricing_price=130, listing_price=float("nan")))
    assert result["conflict_rule"].startswith("Not checked: this listing has no price")
    assert len(result["plan"]) == 4


def test_not_checked_for_a_long_stay_price():
    result = strategy.run(make_state(market_price=80, pricing_price=130, stay_type="long"))
    assert result["conflict_rule"].startswith("Not checked: this listing's price is not a short-stay quote")
    assert len(result["plan"]) == 4


def test_not_checked_when_evidence_is_from_another_snapshot():
    state = make_state(market_price=80, pricing_price=130)
    state["pricing"] = make_agent_result("pricing", 130, snapshot_id="2025-09-22")   # a 2025 price: never mix years
    result = strategy.run(state)
    assert result["conflict_rule"].startswith("Not checked: 'pricing.suggested_price' comes from a different snapshot")
    assert len(result["plan"]) == 4


# --- rule 1: checker

def test_a_result_held_by_name_is_not_used():
    state = make_state()
    state["checker"] = make_checker_result("FAIL", [], ["reviews"], [])
    result = strategy.run(state)
    assert "reviews" not in result["used_agents"]
    assert len(result["plan"]) == 3


def test_a_result_with_a_held_number_is_not_used():
    state = make_state(market_price=80, pricing_price=130)
    state["checker"] = make_checker_result("FAIL", ["pricing.suggested_price"], [], [])   # one wrong number
    result = strategy.run(state)
    assert "pricing" not in result["used_agents"]
    assert result["conflict_rule"] == "Not checked: there is no usable pricing result."


def test_a_missing_result_is_skipped():
    state = make_state()
    state["market"] = None     # the agent crashed
    state["checker"] = None    # and the strategy agent was called without a checker result
    result = strategy.run(state)
    assert "market" not in result["used_agents"]
    assert len(result["plan"]) == 3


# --- the whole workflow

def test_workflow_with_placeholders_states_that_the_check_was_not_made():
    state = run_listing(DEMO_ID)
    assert len(state["strategy"]["plan"]) == 4                      # nothing is dropped
    assert state["strategy"]["conflict_rule"].startswith("Not checked:")   # placeholders carry no price evidence
