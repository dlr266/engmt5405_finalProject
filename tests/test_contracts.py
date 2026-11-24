"""The contract helpers accept valid results and catch broken ones."""
from src.agents import checker, investment, market, pricing, reviews
from src.common.contracts import (find_checker_problems, find_result_problems, make_evidence,
                                  make_result, make_source)
from src.common.state import new_state
from src.graph import strategy


def example_result():
    source = make_source("2026-09-19", "listings", "price_per_night", [1, 2, 3], "median")
    item = make_evidence("market.median_price", "Median price of comparable listings", 192.0,
                         "USD per night", "observed", source)
    return make_result("market", "Your price is above the median.", [item], ["Same room type."], "low", [])


def test_valid_result_has_no_problems():
    assert find_result_problems(example_result()) == []


def test_missing_field_is_caught():
    result = example_result()
    del result["evidence"]
    assert find_result_problems(result) != []


def test_wrong_evidence_kind_is_caught():
    result = example_result()
    result["evidence"][0]["kind"] = "guessed"
    assert find_result_problems(result) != []


def test_evidence_without_source_details_is_caught():
    result = example_result()
    del result["evidence"][0]["source"]["listing_ids"]
    assert find_result_problems(result) != []


def test_a_source_may_carry_extra_fields():
    """The review agent adds review_ids and review_quotes to a source (docs/contracts.md, section 4)."""
    result = example_result()
    result["evidence"][0]["source"]["review_ids"] = ["r1", "r2"]
    result["evidence"][0]["source"]["review_quotes"] = [{"review_id": "r1", "quote": "The heater was broken"}]
    assert find_result_problems(result) == []


def test_every_placeholder_agent_follows_the_contract():
    state = new_state(listing_id=31630602)
    for agent in [market, pricing, reviews, investment]:
        assert find_result_problems(agent.run(state)) == []


def test_placeholder_workflow_runs_in_order():
    """Run every step by hand, the way the graph will, and check the final shapes."""
    state = new_state(listing_id=31630602)
    state["market"] = market.run(state)
    state["pricing"] = pricing.run(state)
    state["reviews"] = reviews.run(state)
    state["investment"] = investment.run(state)
    state["checker"] = checker.run(state)
    state["strategy"] = strategy.run(state)

    assert find_checker_problems(state["checker"]) == []
    assert state["checker"]["status"] == "FLAG"       # placeholders carry a flag
    assert len(state["strategy"]["plan"]) == 4


def test_checker_fails_a_broken_result():
    state = new_state(listing_id=31630602)
    for agent in [market, pricing, reviews, investment]:
        state[agent.run(state)["agent"]] = agent.run(state)
    del state["pricing"]["recommendation"]
    assert checker.run(state)["status"] == "FAIL"
