"""The conflict count (src/graph/conflict_count.py) adds up what the strategy agent's price check does."""
from src.agents import market
from src.common.data import get_listing, load_tables
from src.graph import conflict_count
from src.graph.conflict_count import CHECKED_AGREE, CHECKED_CONFLICT, NOT_CHECKED

DEMO_ID = 31630602      # a demo listing with a short-stay price

# Made-up outcomes: two checks made (one of them a conflict) and two checks not made, for two reasons.
MADE_UP = [
    {"listing_id": 2, "outcome": CHECKED_CONFLICT, "detail": "Followed: market. Set aside: pricing."},
    {"listing_id": 1, "outcome": CHECKED_AGREE, "detail": ""},
    {"listing_id": 3, "outcome": NOT_CHECKED, "detail": "Not checked: this listing has no price to compare with."},
    {"listing_id": 4, "outcome": NOT_CHECKED, "detail": "Not checked: this listing's price is not a short-stay quote."},
]


def test_count_outcomes_adds_up():
    totals = conflict_count.count_outcomes(MADE_UP)
    assert totals["listings"] == 4
    assert totals["checked"] == 2                       # a conflict is also a check that was made
    assert totals["conflicts"] == 1
    assert sum(totals["not_checked"].values()) == 2
    assert len(totals["not_checked"]) == 2              # one line for each reason


def test_report_shows_the_totals_and_each_conflict():
    report = conflict_count.format_report(MADE_UP, "sample", "2026-09-19")
    assert "| Price check made | 2 |" in report
    assert "1 (50.0% of the checks made)" in report
    assert "| 2 | Followed: market. Set aside: pricing. |" in report
    assert "| Not checked: this listing has no price to compare with. | 1 |" in report


def test_report_says_none_when_there_is_no_conflict():
    report = conflict_count.format_report(MADE_UP[1:], "sample", "2026-09-19")
    assert "None." in report
    assert "0 (0.0% of the checks made)" in report


def test_report_of_nothing_does_not_divide_by_zero():
    assert "0 (0.0% of the checks made)" in conflict_count.format_report([], "sample", "2026-09-19")


def test_the_demo_listings_give_18_checks_and_no_conflict():
    """The same numbers as the row of 2026-11-20 in docs/eval_changelog.md: the check runs on 18 of 20."""
    tables = load_tables("sample")
    outcomes = [conflict_count.check_one_listing(get_listing(tables, listing_id))
                for listing_id in tables["demo_listings"]["listing_id"]]
    totals = conflict_count.count_outcomes(outcomes)
    assert totals["listings"] == 20
    assert totals["checked"] == 18
    assert totals["conflicts"] == 0
    assert sum(totals["not_checked"].values()) == 2     # one listing with no price, one long-stay quote


def test_a_crashed_agent_counts_as_not_checked(monkeypatch):
    def crash(state):
        raise ValueError("made-up crash")
    monkeypatch.setattr(market, "run", crash)           # the market agent fails for this one test
    outcome = conflict_count.check_one_listing(get_listing(load_tables("sample"), DEMO_ID))
    assert outcome["outcome"] == NOT_CHECKED
    assert outcome["detail"] == "Not checked: there is no usable market result."
