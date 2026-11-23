"""Offline tests for Person 5's investment and compliance agent."""

from copy import deepcopy

import pytest

from src.agents.investment import monthly_loan_payment, run, scenario_numbers
from src.common.contracts import find_result_problems
from src.common.data import get_listing, load_tables
from src.common.state import new_state
from src.agents import checker

LISTING_ID = 31630602
FINANCE = {
    "purchase_price": 300000.0,
    "down_payment_percent": 20.0,
    "annual_interest_percent": 6.0,
    "loan_term_years": 30.0,
    "monthly_fixed_expenses": 150.0,
}


def make_state(listing_id=LISTING_ID, inputs=None):
    state = new_state(listing_id, investment_inputs=inputs)
    state["listing"] = get_listing(load_tables(), listing_id)
    return state


def by_claim(result):
    return {item["claim_id"]: item["value"] for item in result["evidence"]}


def test_loan_payment_zero_interest_and_standard_amortization():
    assert monthly_loan_payment(120000, 0, 10) == pytest.approx(1000)
    assert monthly_loan_payment(240000, 6, 30) == pytest.approx(1438.92, abs=0.02)


def test_scenario_formula():
    result = scenario_numbers(200, .50, .35, 100, 500)
    assert result["monthly_revenue"] == 3041.67
    assert result["monthly_operating_expenses"] == 1164.58
    assert result["monthly_cash_flow"] == 1377.08


def test_three_scenarios_have_evidence_and_are_ordered():
    result = run(make_state(inputs=FINANCE))
    values = by_claim(result)
    assert find_result_problems(result) == []
    assert values["investment.conservative.monthly_cash_flow"] < values["investment.base.monthly_cash_flow"]
    assert values["investment.base.monthly_cash_flow"] < values["investment.optimistic.monthly_cash_flow"]
    assert values["investment.input.purchase_price"] == 300000
    assert values["investment.license_as_listed"] == "R19000038537"


def test_missing_finance_inputs_are_flagged_not_invented():
    result = run(make_state())
    assert not any("monthly_cash_flow" in item["claim_id"] for item in result["evidence"])
    assert "missing_or_invalid_purchase_price" in result["flags"]
    assert find_result_problems(result) == []


def test_non_short_quote_is_never_treated_as_nightly_income():
    result = run(make_state(40674594, FINANCE))
    assert "non_short_stay_quote" in " ".join(result["flags"])
    assert not any("monthly_cash_flow" in item["claim_id"] for item in result["evidence"])


def test_user_nightly_rate_allows_non_short_listing_as_assumption():
    inputs = dict(FINANCE, nightly_rate=185)
    result = run(make_state(40674594, inputs))
    assert by_claim(result)["investment.nightly_rate"] == 185
    assert any("monthly_cash_flow" in item["claim_id"] for item in result["evidence"])


def test_missing_registration_and_unknown_zone_are_flags():
    result = run(make_state(1111594719067783542, FINANCE))
    assert any("registration_not_shown" in flag for flag in result["flags"])
    assert any("restricted_zone_not_verified" in flag for flag in result["flags"])


def test_checker_accepts_assumptions_and_provenance_without_fail():
    state = make_state(inputs=FINANCE)
    result = run(state)
    state["investment"] = result
    state["market"] = state["pricing"] = state["reviews"] = None
    # The other agents are deliberately absent: only inspect investment lines.
    checked = checker.run(state)
    assert not any(line.startswith("FAIL investment:") for line in checked["trace"])
    assert "investment.license_as_listed" not in checked["invalid_sources"]


def test_input_validation_rejects_out_of_range_numbers():
    inputs = deepcopy(FINANCE)
    inputs["down_payment_percent"] = 110
    result = run(make_state(inputs=inputs))
    assert "down_payment_percent_out_of_range" in result["flags"]
    assert not any("monthly_cash_flow" in i["claim_id"] for i in result["evidence"])

def test_short_loan_term_returns_flag():
    inputs = dict(FINANCE)
    inputs["loan_term_years"] = 0.01

    result = run(make_state(inputs=inputs))

    assert "loan_term_shorter_than_one_month" in result["flags"]
    assert not any(
        "monthly_cash_flow" in item["claim_id"]
        for item in result["evidence"]
    )