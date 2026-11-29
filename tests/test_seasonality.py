"""Tests for the 2025 month factor (task F5). They use small hand-made tables, so they run offline."""
import numpy as np
import pandas as pd
import pytest

from models.seasonality import median_changes, month_factors, panel_of_prices


def snapshot(prices, definition="base_nightly_price_2025"):
    """A tiny 2025-style listings table: three short-stay listings with the given prices."""
    return pd.DataFrame({
        "id": [1, 2, 3], "price_per_night": prices, "stay_type": ["short"] * 3,
        "host_is_superhost": ["f"] * 3, "license": [None] * 3, "price_definition": [definition] * 3,
    })


def test_month_factor_finds_the_cheaper_month():
    # Every listing is 20% cheaper in March than in June and September.
    tables = {"Mar": snapshot([80.0, 160.0, 240.0]), "Jun": snapshot([100.0, 200.0, 300.0]),
              "Sep": snapshot([100.0, 200.0, 300.0])}
    panel, dropped = panel_of_prices(tables, price_cap=5000)
    factors = month_factors(panel, threshold=0.03, samples=50, seed=0).set_index("snapshot")
    assert factors.loc["Mar", "slower_month"] and not factors.loc["Jun", "slower_month"]
    assert np.isclose(factors.loc["Jun", "month_factor"] / factors.loc["Mar", "month_factor"], 1.25, atol=1e-3)
    assert dropped == {"Mar": 0, "Jun": 0, "Sep": 0}


def test_placeholder_prices_are_dropped():
    tables = {"Mar": snapshot([100.0, 200.0, 300.0]), "Jun": snapshot([100.0, 40000.0, 300.0]),
              "Sep": snapshot([100.0, 200.0, 300.0])}
    panel, dropped = panel_of_prices(tables, price_cap=5000)
    assert dropped["Jun"] == 1
    assert list(panel.index) == [1, 3]           # listing 2 is not in every snapshot after the cap


def test_2026_prices_are_refused():
    tables = {"Mar": snapshot([100.0, 200.0, 300.0]), "Sep 2026": snapshot([100.0, 200.0, 300.0], "quote_per_night_2026")}
    with pytest.raises(ValueError):
        panel_of_prices(tables, price_cap=5000)


def test_median_change_between_snapshots():
    panel = pd.DataFrame({"Mar": [100.0, 200.0], "Jun": [110.0, 220.0]})
    changes = median_changes(panel)
    assert changes.loc[0, "median_change_pct"] == 10.0
