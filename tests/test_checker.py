"""The checker passes correct results and catches wrong numbers, fake listing IDs and broken sources.

Every test builds fake agent results by hand, so no other agent needs to be finished.
Owner: Ziling Yan.
"""
from src.agents import checker
from src.common.contracts import (ADVISOR_AGENTS, find_checker_problems, make_evidence,
                                  make_result, make_source)
from src.common.data import load_tables
from src.common.state import new_state

DEMO_ID = 31630602
SNAPSHOT = "2026-09-19"


def neighbours():
    """The demo listing and five listings with a price in the same area and room type."""
    listings = load_tables()["listings"]
    me = listings[listings["id"] == DEMO_ID].iloc[0]
    same = listings[(listings["neighbourhood"] == me["neighbourhood"])
                    & (listings["room_type"] == me["room_type"])].dropna(subset=["price_per_night"])
    return same.head(6)


def median_item(value=None, listing_ids=None, column="price_per_night", calculation="median"):
    rows = neighbours()
    true_median = float(rows["price_per_night"].median())
    source = make_source(SNAPSHOT, "listings", column, listing_ids or rows["id"].tolist(), calculation)
    return make_evidence("market.median_price", "Median price of comparable listings",
                         true_median if value is None else value, "USD per night", "observed", source)


def clean_result(agent, evidence, recommendation="Your price looks fine.", flags=None, uncertainty="low"):
    return make_result(agent, recommendation, evidence, ["Comparable means same area and room type."],
                       uncertainty, flags or [])


def state_with(market_result):
    """A state where market holds the given result and the other three agents return clean, empty results."""
    state = new_state(DEMO_ID)
    for name in ADVISOR_AGENTS:
        state[name] = clean_result(name, [])
    state["market"] = market_result
    return state


# ----- correct results ---------------------------------------------------------------

def test_correct_results_pass():
    result = checker.run(state_with(clean_result("market", [median_item()])))
    assert find_checker_problems(result) == []
    assert result["status"] == "PASS"
    assert result["held_items"] == []
    assert any("market.median_price: recomputed median" in line for line in result["trace"])


def test_small_rounding_is_allowed():
    true_median = median_item()["value"]
    result = checker.run(state_with(clean_result("market", [median_item(true_median * 1.005)])))
    assert result["status"] == "PASS"   # 0.5% off is inside the 1% tolerance


def test_every_supported_calculation_is_recomputed():
    rows = neighbours()
    prices = rows["price_per_night"]
    expected = {"mean": prices.mean(), "min": prices.min(), "max": prices.max(),
                "sum": prices.sum(), "count": prices.count()}
    for calculation, value in expected.items():
        item = median_item(float(value), calculation=calculation)
        assert checker.run(state_with(clean_result("market", [item])))["status"] == "PASS", calculation


def test_calculation_names_with_extra_words_are_read():
    listings = load_tables()["listings"]
    my_price = float(listings.loc[listings["id"] == DEMO_ID, "price_per_night"].iloc[0])
    item = median_item(round(my_price), listing_ids=[DEMO_ID], calculation="value as listed")
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "PASS"


def test_whole_dollar_rounding_is_allowed_for_small_numbers():
    rows = neighbours()
    cheapest = float(rows["price_per_night"].min())
    item = median_item(round(cheapest), calculation="min")
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "PASS"


def test_single_listing_value_is_checked():
    listings = load_tables()["listings"]
    my_price = float(listings.loc[listings["id"] == DEMO_ID, "price_per_night"].iloc[0])
    item = median_item(my_price, listing_ids=[DEMO_ID], calculation="value")
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "PASS"


def test_numbers_in_the_text_that_match_evidence_pass():
    item = median_item()
    text = "Nearby listings charge a median of $%.0f per night." % item["value"]
    result = checker.run(state_with(clean_result("market", [item], recommendation=text)))
    assert result["status"] == "PASS"


# ----- wrong results: the run must stop ----------------------------------------------

def test_wrong_number_fails():
    true_median = median_item()["value"]
    result = checker.run(state_with(clean_result("market", [median_item(true_median + 40)])))
    assert result["status"] == "FAIL"
    assert "market.median_price" in result["held_items"]
    assert "market.median_price" in result["invalid_sources"]


def test_fake_listing_id_fails():
    item = median_item(listing_ids=[DEMO_ID, 999999999])
    result = checker.run(state_with(clean_result("market", [item])))
    assert result["status"] == "FAIL"
    assert any("999999999" in line for line in result["trace"])


def test_column_that_does_not_exist_fails():
    result = checker.run(state_with(clean_result("market", [median_item(column="made_up_column")])))
    assert result["status"] == "FAIL"


def test_missing_agent_result_fails():
    state = state_with(clean_result("market", [median_item()]))
    state["pricing"] = None
    result = checker.run(state)
    assert result["status"] == "FAIL"
    assert "pricing" in result["held_items"]


def test_result_that_breaks_the_contract_fails():
    result = checker.run(state_with({"agent": "market"}))
    assert result["status"] == "FAIL"
    assert "market" in result["held_items"]


def test_modeled_value_that_is_not_a_number_fails():
    source = make_source(SNAPSHOT, "listings", "price_per_night", [DEMO_ID], "model prediction")
    item = make_evidence("pricing.next_friday", "Suggested price next Friday", "about 150",
                         "USD per night", "modeled", source)
    result = checker.run(state_with(clean_result("market", [item])))
    assert result["status"] == "FAIL"


# ----- valid but needs a person: FLAG --------------------------------------------------

def test_number_in_text_without_evidence_is_flagged():
    text = "Raise your price to $250 and you will earn 30% more."
    result = checker.run(state_with(clean_result("market", [median_item()], recommendation=text)))
    assert result["status"] == "FLAG"
    assert any("$250" in line and "30%" in line for line in result["trace"])


def test_dates_and_licence_numbers_in_text_are_ignored():
    text = "Data from snapshot 2026-09-19. Licence R22000081479 is on file."
    result = checker.run(state_with(clean_result("market", [], recommendation=text)))
    assert result["status"] == "PASS"


def test_calculation_the_checker_cannot_recompute_is_flagged():
    result = checker.run(state_with(clean_result("market", [median_item(calculation="trimmed mean")])))
    assert result["status"] == "FLAG"


def test_agent_flags_and_high_uncertainty_are_flagged():
    flagged = checker.run(state_with(clean_result("market", [median_item()], flags=["only 3 comparables"])))
    unsure = checker.run(state_with(clean_result("market", [median_item()], uncertainty="high")))
    assert flagged["status"] == "FLAG"
    assert unsure["status"] == "FLAG"


def test_modeled_value_that_is_a_number_passes():
    source = make_source(SNAPSHOT, "listings", "price_per_night", [DEMO_ID], "model prediction")
    item = make_evidence("pricing.next_friday", "Suggested price next Friday", 151.0,
                         "USD per night", "modeled", source)
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "PASS"


def test_table_not_in_this_data_is_flagged_not_failed():
    source = make_source("2026-06-24", "listings", "price_per_night", [DEMO_ID], "median")
    item = make_evidence("pricing.june_median", "Median price in June", 120.0, "USD per night", "observed", source)
    result = checker.run(state_with(clean_result("market", [item])))
    assert result["status"] == "FLAG"   # the June snapshot is only in the full data, so it cannot be recomputed here


def test_same_claim_id_twice_is_flagged():
    result = checker.run(state_with(clean_result("market", [median_item(), median_item()])))
    assert result["status"] == "FLAG"


# ----- reviews cited in a source -------------------------------------------------------

def review_item(value=None, review_ids=None, quotes=None, listing_id=DEMO_ID):
    """A complaint count built from two real reviews of the demo listing, the way the reviews agent writes it."""
    reviews = load_tables()["reviews"]
    mine = reviews[reviews["listing_id"] == DEMO_ID].head(2)
    ids = [str(review_id) for review_id in mine["review_id"]]
    real_quotes = [{"review_id": str(r.review_id), "quote": str(r.comments)[:20]} for r in mine.itertuples()]
    source = make_source(SNAPSHOT, "reviews", "comments", [listing_id], "Python count of distinct review IDs")
    source["review_ids"] = ids if review_ids is None else review_ids
    source["review_quotes"] = real_quotes if quotes is None else quotes
    return make_evidence("reviews.complaint_noise", "noise complaints",
                         len(source["review_ids"]) if value is None else value, "reviews", "modeled", source)


def test_real_review_citations_pass():
    result = checker.run(state_with(clean_result("market", [review_item()])))
    assert result["status"] == "PASS"
    assert any("cited reviews exist" in line for line in result["trace"])


def test_review_id_that_does_not_exist_fails():
    item = review_item()
    item["source"]["review_ids"] = item["source"]["review_ids"] + ["123"]
    item["value"] = len(item["source"]["review_ids"])
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "FAIL"


def test_invented_quote_fails():
    item = review_item()
    item["source"]["review_quotes"][0]["quote"] = "The room smelled of smoke"
    assert checker.run(state_with(clean_result("market", [item])))["status"] == "FAIL"


def test_count_that_does_not_match_the_cited_reviews_fails():
    assert checker.run(state_with(clean_result("market", [review_item(value=5)])))["status"] == "FAIL"
