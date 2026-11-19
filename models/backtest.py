"""Temporal backtest for the pricing model (tasks 2.4 and 3.2). Owner: Narain.

Train on the June 24, 2026 snapshot. Predict the September 19, 2026 short-stay prices of the same listings.
Compare the model with three baselines and write the results to models/results/.

Run it after the data pipeline has built data/curated/:

    uv run python -m src.data_pipeline.build      # once, downloads the data
    uv run python -m models.backtest

Methods compared (all trained on June data only):
- ridge / gradient_boosting: the regression models on log price
- neighbourhood_median: median June price for the same neighbourhood and room type (fallback: room type)
- comparable_median: median June price of comparable listings (market agent's limits)
- last_price: the listing's own June price (a reference only: a new host would not have one)
"""
import numpy as np
import pandas as pd

from models.pricing_model import (comparable_median, error_measures, fit_price_model, group_baseline,
                                  predict_prices, price_range, short_stay_rows, trim_outliers)
from src.common.config import REPO_ROOT, load_settings
from src.common.data import load_table, require_same_price_definition

TRAIN_SNAPSHOT = "listings_2026-06-24"
TEST_SNAPSHOT = "listings"   # the main snapshot, 2026-09-19
RESULTS = REPO_ROOT / "models" / "results"


def markdown_table(table):
    """A pandas table as a Markdown table (no extra package needed)."""
    lines = ["| " + " | ".join(table.columns) + " |", "|" + "---|" * len(table.columns)]
    for values in table.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in values) + " |")
    return "\n".join(lines)


def main():
    settings = load_settings()
    pricing, market = settings["pricing"], settings["market"]

    june = load_table(TRAIN_SNAPSHOT)
    september = load_table(TEST_SNAPSHOT)
    require_same_price_definition(june, september)   # stops if a 2025 price slipped in

    # Training set: June short-stay prices, extreme prices trimmed.
    train_all = short_stay_rows(june)
    train, (cut_low, cut_high) = trim_outliers(train_all, pricing["outlier_low_percentile"],
                                               pricing["outlier_high_percentile"])
    # Test set: September short-stay prices of listings that also had a June short-stay price.
    test = short_stay_rows(september)
    test = test[test["id"].isin(train_all["id"])].reset_index(drop=True)
    june_price = train_all.set_index("id")["price_per_night"]
    actual = test["price_per_night"].to_numpy()
    in_cutoffs = (actual >= cut_low) & (actual <= cut_high)   # test prices inside the June 1st-99th percentile range

    predictions = {}
    ranges = {}
    for model_type in ["ridge", "gradient_boosting"]:
        model = fit_price_model(train, pricing, model_type=model_type)
        predictions[model_type] = predict_prices(model, test)
        ranges[model_type] = price_range(model, predictions[model_type])

    predictions["neighbourhood_median"], _ = group_baseline(train, test, pricing["min_group_size"])

    comparable, used_fallback = [], 0
    neighbourhood = predictions["neighbourhood_median"]
    for i, row in test.iterrows():
        median, _ = comparable_median(train, row, market)
        if median is None:                 # too few comparables: use the neighbourhood median instead
            median, used_fallback = neighbourhood[i], used_fallback + 1
        comparable.append(median)
    predictions["comparable_median"] = np.array(comparable)
    predictions["last_price"] = test["id"].map(june_price).to_numpy()

    # Error table: every method on all test listings, and on test prices inside the June cut-offs.
    rows = []
    for method, predicted in predictions.items():
        for subset, mask in [("all", np.ones(len(test), bool)), ("within_june_cutoffs", in_cutoffs)]:
            measures = error_measures(actual[mask], predicted[mask])
            if method in ranges:
                low, high = ranges[method]
                inside = (actual[mask] >= low[mask]) & (actual[mask] <= high[mask])
                measures["range_coverage_pct"] = float(inside.mean() * 100)
            rows.append({"method": method, "test_set": subset, **measures})
    results = pd.DataFrame(rows)

    # Error by room type for the configured model (where does it do worst?).
    chosen = pricing["model_type"]
    by_room = []
    for room_type, group in test.groupby("room_type"):
        idx = group.index.to_numpy()
        by_room.append({"room_type": room_type, **error_measures(actual[idx], predictions[chosen][idx]),
                        "baseline_mae": error_measures(actual[idx], predictions["neighbourhood_median"][idx])["mae"]})
    by_room = pd.DataFrame(by_room)

    RESULTS.mkdir(exist_ok=True)
    results.to_csv(RESULTS / "backtest_results.csv", index=False)
    by_room.to_csv(RESULTS / "backtest_by_room_type.csv", index=False)
    pd.DataFrame({"id": test["id"], "room_type": test["room_type"], "actual": actual,
                  **{m: np.round(p, 2) for m, p in predictions.items()}}).to_csv(
        RESULTS / "backtest_predictions.csv", index=False)

    summary = [
        "# Pricing backtest: train June 24, 2026 -> test September 19, 2026",
        "",
        "Written by `uv run python -m models.backtest`. Do not edit by hand.",
        "",
        "- Training listings (June short stays, prices between $%.2f and $%.2f): %d" % (cut_low, cut_high, len(train)),
        "- Test listings (September short stays that also had a June short-stay price): %d" % len(test),
        "- Comparable median fell back to the neighbourhood median for %d listings (too few comparables)" % used_fallback,
        "- Price range: %d%% to %d%% quantile of out-of-fold errors" % (pricing["range_low_quantile"] * 100,
                                                                        pricing["range_high_quantile"] * 100),
        "- `last_price` is a reference only. A new listing has no earlier price.",
        "",
        "## Errors (USD per night)",
        "",
        markdown_table(results.round(2)),
        "",
        "## Error by room type (%s model)" % chosen,
        "",
        markdown_table(by_room.round(2)),
        "",
    ]
    (RESULTS / "backtest_summary.md").write_text("\n".join(summary))
    print("\n".join(summary))


if __name__ == "__main__":
    main()
