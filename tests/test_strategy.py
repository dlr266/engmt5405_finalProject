"""The strategy agent applies its three written rules: checker rule, price conflict rule, order rule."""
from src.common.config import load_settings
from src.common.contracts import ADVISOR_AGENTS, make_checker_result, make_evidence, make_result, make_source
from src.common.state import new_state
from src.graph import strategy
from src.graph.build_graph import run_listing

DEMO_ID = 31630602      # a demo listing with a short-stay price
SNAPSHOT = "2026-09-19"


def make_agent_result(name, prices=None, uncertainty="low", snapshot_id=SNAPSHOT):
    """A small valid agent result. prices is {claim ID: number}. Each one becomes an evidence item."""
    evidence = []
    for claim_id, price in (prices or {}).items():
        source = make_source(snapshot_id, "listings", "price_per_night", [DEMO_ID], "test value")
        evidence.append(make_evidence(claim_id, "A price", price, "USD per night", "observed", source))
    return make_result(name, "Advice from the %s agent." % name, evidence, [], uncertainty, [])


def market_prices(median):
    """The market agent's evidence: one median price, under the claim ID in the settings."""
    if median is None:
        return {}
    return {load_settings()["strategy"]["market_price_claim"]: median}


def pricing_prices(price_range):
    """The pricing agent's evidence: a (low, high) range, under the two claim IDs in the settings."""
    if price_range is None:
        return {}
    settings = load_settings()["strategy"]
    low, high = price_range
    return {settings["pricing_range_low_claim"]: low, settings["pricing_range_high_claim"]: high}


def make_state(market_price=None, pricing_range=None, market_uncertainty="low", pricing_uncertainty="low",
               listing_price=100.0, stay_type="short"):
    """A state as it looks when the strategy agent runs: four agent results and a checker result.

    The listing's own price is 100 unless a test says otherwise. So a pricing range of (110, 150)
    points higher, (60, 80) points lower, and (90, 140) says the price is fine.
    """
    state = new_state(DEMO_ID)
    state["listing"] = {"id": DEMO_ID, "price_per_night": listing_price, "stay_type": stay_type}
    state["market"] = make_agent_result("market", market_prices(market_price), market_uncertainty)
    state["pricing"] = make_agent_result("pricing", pricing_prices(pricing_range), pricing_uncertainty)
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
    result = strategy.run(make_state(market_price=130, pricing_range=(110, 150)))   # both above the listing's 100
    assert result["conflict_rule"] == ""
    assert len(result["plan"]) == 4


def test_no_conflict_when_market_says_keep_the_price():
    result = strategy.run(make_state(market_price=103, pricing_range=(60, 80)))    # 103 is within 5% of 100
    assert result["conflict_rule"] == ""
    assert len(result["plan"]) == 4


def test_no_conflict_when_the_price_is_inside_the_pricing_range():
    # Market points lower. The listing's 100 is inside the pricing range, so pricing says "keep it".
    result = strategy.run(make_state(market_price=80, pricing_range=(90, 140)))
    assert result["conflict_rule"] == ""
    assert len(result["plan"]) == 4


def test_conflict_follows_the_agent_with_lower_uncertainty():
    state = make_state(market_price=80, pricing_range=(120, 150), market_uncertainty="high", pricing_uncertainty="low")
    result = strategy.run(state)
    assert "market" not in result["used_agents"]          # market is less sure, so it is set aside
    assert "pricing" in result["used_agents"]
    assert "Advice from the market agent." not in result["plan"]
    assert "Followed: pricing (low uncertainty). Set aside: market (high uncertainty)." in result["conflict_rule"]
    assert "market evidence points to a lower price" in result["conflict_rule"]
    assert "pricing evidence points to a higher price" in result["conflict_rule"]


def test_conflict_on_a_tie_follows_the_agent_in_the_settings():
    state = make_state(market_price=130, pricing_range=(60, 80), market_uncertainty="medium", pricing_uncertainty="medium")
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


def test_range_direction_compares_the_listing_price_with_both_ends():
    assert strategy.range_direction(110, 150, 100) == "higher"   # the listing's 100 is below the whole range
    assert strategy.range_direction(60, 80, 100) == "lower"      # the listing's 100 is above the whole range
    assert strategy.range_direction(90, 140, 100) == "same"      # inside the range
    assert strategy.range_direction(100, 140, 100) == "same"     # exactly on the low end counts as inside


# --- rule 2: cases where the check cannot be made. Nothing is set aside and the reason is stated.

def test_not_checked_when_the_evidence_is_missing():
    result = strategy.run(make_state(market_price=None, pricing_range=(120, 150)))
    assert result["conflict_rule"].startswith("Not checked: the market result has no number")
    assert len(result["plan"]) == 4


def test_not_checked_when_half_of_the_pricing_range_is_missing():
    state = make_state(market_price=80, pricing_range=(120, 150))
    state["pricing"]["evidence"].pop()   # remove the high end of the range
    result = strategy.run(state)
    assert result["conflict_rule"].startswith("Not checked: the pricing result has no number with the claim ID 'pricing.range_high'")
    assert len(result["plan"]) == 4


def test_not_checked_when_the_listing_has_no_price():
    result = strategy.run(make_state(market_price=80, pricing_range=(120, 150), listing_price=float("nan")))
    assert result["conflict_rule"].startswith("Not checked: this listing has no price")
    assert len(result["plan"]) == 4


def test_not_checked_for_a_long_stay_price():
    result = strategy.run(make_state(market_price=80, pricing_range=(120, 150), stay_type="long"))
    assert result["conflict_rule"].startswith("Not checked: this listing's price is not a short-stay quote")
    assert len(result["plan"]) == 4


def test_not_checked_when_evidence_is_from_another_snapshot():
    state = make_state(market_price=80, pricing_range=(120, 150))
    # A 2025 price range: never mix years.
    state["pricing"] = make_agent_result("pricing", pricing_prices((120, 150)), snapshot_id="2025-09-22")
    result = strategy.run(state)
    assert result["conflict_rule"].startswith("Not checked: 'pricing.range_low' comes from a different snapshot")
    assert len(result["plan"]) == 4


# --- rule 1: checker

def test_a_result_held_by_name_is_not_used():
    state = make_state()
    state["checker"] = make_checker_result("FAIL", [], ["reviews"], [])
    result = strategy.run(state)
    assert "reviews" not in result["used_agents"]
    assert len(result["plan"]) == 3


def test_a_result_held_the_way_the_checker_writes_it_is_not_used():
    state = make_state()
    state["checker"] = make_checker_result("FAIL", [], ["reviews.*"], [])   # the checker's form for a whole result
    result = strategy.run(state)
    assert "reviews" not in result["used_agents"]
    assert len(result["plan"]) == 3


def test_a_result_with_a_held_number_is_not_used():
    state = make_state(market_price=80, pricing_range=(120, 150))
    state["checker"] = make_checker_result("FAIL", ["pricing.range_low"], [], [])   # one wrong number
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

def test_the_real_agents_use_the_claim_ids_in_the_settings():
    """If an agent renames one of these claim IDs, the price check stops without an error. This test catches it."""
    settings = load_settings()["strategy"]
    state = run_listing(DEMO_ID)
    for claim_id in [settings["pricing_range_low_claim"], settings["pricing_range_high_claim"]]:
        assert strategy.find_evidence(state["pricing"], claim_id) is not None
    if "placeholder" not in state["market"]["flags"]:   # skipped until the real market agent is merged
        assert strategy.find_evidence(state["market"], settings["market_price_claim"]) is not None


def test_workflow_states_why_when_the_check_was_not_made():
    state = run_listing(DEMO_ID)
    plan = state["strategy"]
    assert len(plan["plan"]) >= 3                               # at most one agent is ever set aside
    if "placeholder" in state["market"]["flags"]:               # a placeholder carries no price evidence
        assert plan["conflict_rule"].startswith("Not checked: the market result has no number")
