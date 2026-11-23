"""Tests for the pricing agent and model. They run offline on the committed sample data."""
import re

import numpy as np
import pandas as pd

from models.pricing_model import (adjust_for_stay, comparable_median, error_measures, fit_weekend_effect,
                                  group_baseline, short_stay_rows, trim_outliers, weekday_weekend_prices,
                                  weekend_share)
from src.agents import pricing
from src.common.contracts import find_result_problems
from src.common.state import new_state

NORMAL = 31630602               # demo case: normal short-stay listing
NO_PRICE = 1252943953599434616  # demo case: no price
LONG_STAY = 40674594            # demo case: only a 32-night quote


def evidence_values(result):
    return {item["claim_id"]: item["value"] for item in result["evidence"]}


def test_normal_listing_gives_a_valid_range():
    result = pricing.run(new_state(NORMAL))
    assert find_result_problems(result) == []
    values = evidence_values(result)
    assert values["pricing.range_low"] <= values["pricing.estimate"] <= values["pricing.range_high"]
    assert "pricing.current_price" in values


def test_every_number_in_the_text_is_in_the_evidence():
    result = pricing.run(new_state(NORMAL))
    values = {int(v) for v in evidence_values(result).values()}
    for number in re.findall(r"\$(\d+)", result["recommendation"]):
        assert int(number) in values


def test_no_price_is_flagged_and_not_invented():
    result = pricing.run(new_state(NO_PRICE))
    assert find_result_problems(result) == []
    assert any(flag.startswith("no_price") for flag in result["flags"])
    assert "pricing.current_price" not in evidence_values(result)
    assert result["uncertainty"] == "high"


def test_long_stay_quote_is_not_compared():
    result = pricing.run(new_state(LONG_STAY))
    assert any(flag.startswith("not_short_stay_quote") for flag in result["flags"])
    assert "pricing.current_price" not in evidence_values(result)


def test_unknown_listing_returns_a_flag():
    result = pricing.run(new_state(123))
    assert find_result_problems(result) == []
    assert result["flags"] == ["listing_not_found"]
    assert result["evidence"] == []


def test_estimates_are_labeled_modeled():
    result = pricing.run(new_state(NORMAL))
    kinds = {item["claim_id"]: item["kind"] for item in result["evidence"]}
    assert kinds["pricing.estimate"] == "modeled"
    assert kinds["pricing.current_price"] == "observed"


# ---- small hand-made table for the model helpers

def tiny_table():
    return pd.DataFrame({
        "id": [1, 2, 3, 4, 5, 6],
        "neighbourhood": ["A", "A", "A", "B", "B", "B"],
        "room_type": ["Entire home/apt"] * 6,
        "accommodates": [2, 2, 3, 2, 4, 9],
        "latitude": [41.90, 41.901, 41.902, 41.95, 41.951, 41.952],
        "longitude": [-87.65] * 6,
        "price_per_night": [100.0, 120.0, 110.0, 300.0, 310.0, 5000.0],
        "stay_type": ["short"] * 5 + ["long"],
        "host_is_superhost": ["t", "f", "f", "t", "f", "f"],
        "license": ["R1", None, "R3", "", "R5", "R6"],
    })


def test_short_stay_rows_drop_other_stays():
    rows = short_stay_rows(tiny_table())
    assert list(rows["id"]) == [1, 2, 3, 4, 5]
    assert list(rows["has_license"]) == [1.0, 0.0, 1.0, 0.0, 1.0]


def test_trim_outliers_keeps_middle_prices():
    kept, (low, high) = trim_outliers(tiny_table(), 0, 80)
    assert 5000.0 not in kept["price_per_night"].tolist()


def test_group_baseline_falls_back_when_group_is_small():
    table = tiny_table()
    prices, basis = group_baseline(table, table.head(1), min_group_size=3)
    assert prices[0] == 110.0 and basis == ["neighbourhood and room type"]
    prices, basis = group_baseline(table, table.head(1), min_group_size=4)
    assert basis == ["room type only"]


def test_comparable_median_uses_nearby_similar_listings():
    table = tiny_table()
    limits = {"max_distance_km": 1.0, "max_capacity_difference": 2, "max_comparables": 20, "min_comparables": 2}
    median, ids = comparable_median(table, table.iloc[0], limits)
    assert ids == [2, 3] and median == 115.0
    limits["min_comparables"] = 5
    median, _ = comparable_median(table, table.iloc[0], limits)
    assert median is None


def test_error_measures():
    measures = error_measures([100, 200], [110, 180])
    assert measures["mae"] == 15.0
    assert np.isclose(measures["rmse"], np.sqrt((100 + 400) / 2))


# ---- weekend adjustment (task 5.2)

def test_weekend_share_counts_friday_and_saturday_nights():
    stays = pd.DataFrame({"quote_checkin": ["2026-11-20", "2026-11-23", "2026-11-19", None],
                          "quote_nights": [2, 2, 2, 2]})          # Fri+Sat, Mon+Tue, Thu+Fri, missing
    shares = weekend_share(stays, ["Friday", "Saturday"])
    assert list(shares[:3]) == [1.0, 0.0, 0.5]
    assert np.isnan(shares[3])


def test_weekend_effect_recovers_a_known_slope():
    shares = np.array([0.0, 0.0, 0.5, 0.5, 1.0, 1.0])
    effect = fit_weekend_effect(0.1 * shares - 0.05, shares)      # errors grow by 0.1 per unit of weekend share
    assert np.isclose(effect["weekend_slope"], 0.1)
    assert np.isclose(effect["weekend_mean_share"], 0.5)


def test_weekend_night_costs_more_when_slope_is_positive():
    model = {"weekend_slope": 0.1, "weekend_mean_share": 0.5}
    weekday, weekend = weekday_weekend_prices(model, 100.0)
    assert weekday < 100.0 < weekend
    assert np.isclose(weekend / weekday, np.exp(0.1))
    assert np.isclose(adjust_for_stay(model, np.array([100.0]), np.array([np.nan]))[0], 100.0)   # unknown -> unchanged


def test_agent_gives_weekday_and_weekend_prices():
    result = pricing.run(new_state(NORMAL))
    values = evidence_values(result)
    kinds = {item["claim_id"]: item["kind"] for item in result["evidence"]}
    assert "pricing.weekday_estimate" in values and "pricing.weekend_estimate" in values
    assert kinds["pricing.weekday_estimate"] == kinds["pricing.weekend_estimate"] == "modeled"
