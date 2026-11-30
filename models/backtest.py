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
Each test listing's own June row is held out of training (settings: backtest_folds, random_seed).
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


def run_backtest(train_name, test_name, train_label, test_label, prefix, price_cap=None,
                 cutoff_label="within_train_cutoffs", write_predictions=True,
                 command="models.backtest"):
    """Train on one snapshot, predict the next snapshot's short-stay prices of the same listings.

    train_name, test_name: table names for load_table(), for example "listings_2026-06-24".
    train_label, test_label: words for the summary, for example "June 24, 2026".
    prefix: start of the result file names in models/results/.
    price_cap: drop prices above this in both snapshots (2025 files hold placeholder prices such as $40,000).
    Returns the summary text.
    """
    settings = load_settings()
    pricing, market = settings["pricing"], settings["market"]

    train_table = load_table(train_name)
    test_table = load_table(test_name)
    require_same_price_definition(train_table, test_table)   # stops if two kinds of price would be compared

    # All training short-stay prices, and the cut-offs used to mark extreme prices.
    train_all = short_stay_rows(train_table)
    test = short_stay_rows(test_table)
    capped = {"train": 0, "test": 0}
    if price_cap is not None:                                # placeholder prices: drop them before anything else
        capped = {"train": int((train_all["price_per_night"] > price_cap).sum()),
                  "test": int((test["price_per_night"] > price_cap).sum())}
        train_all = train_all[train_all["price_per_night"] <= price_cap]
        test = test[test["price_per_night"] <= price_cap]
    _, (cut_low, cut_high) = trim_outliers(train_all, pricing["outlier_low_percentile"],
                                           pricing["outlier_high_percentile"])
    # Test set: short-stay prices of listings that also had a short-stay price in the training snapshot.
    test = test[test["id"].isin(train_all["id"])].reset_index(drop=True)
    train_price = train_all.set_index("id")["price_per_night"]
    actual = test["price_per_night"].to_numpy()
    in_cutoffs = (actual >= cut_low) & (actual <= cut_high)   # test prices inside the training 1st-99th percentile range

    # Hold out each test listing's own training row: split the test listings into folds, and for each fold
    # train on every other listing. No method ever sees the listing it is predicting.
    folds = pricing["backtest_folds"]
    rng = np.random.default_rng(pricing["random_seed"])
    test_fold = rng.permutation(len(test)) % folds          # fold number for each test listing

    methods = ["ridge", "gradient_boosting", "neighbourhood_median", "comparable_median"]
    predictions = {m: np.full(len(test), np.nan) for m in methods}
    ranges = {m: (np.full(len(test), np.nan), np.full(len(test), np.nan)) for m in ["ridge", "gradient_boosting"]}
    used_fallback, train_sizes = 0, []

    for fold in range(folds):
        idx = np.where(test_fold == fold)[0]                 # positions of this fold's test listings
        rows = test.iloc[idx]
        held_out = train_all[~train_all["id"].isin(rows["id"])]
        train, _ = trim_outliers(held_out, pricing["outlier_low_percentile"], pricing["outlier_high_percentile"])
        train_sizes.append(len(train))

        for model_type in ["ridge", "gradient_boosting"]:
            model = fit_price_model(train, pricing, model_type=model_type)
            predictions[model_type][idx] = predict_prices(model, rows)
            low, high = price_range(model, predictions[model_type][idx])
            ranges[model_type][0][idx], ranges[model_type][1][idx] = low, high

        neighbourhood, _ = group_baseline(train, rows, pricing["min_group_size"])
        predictions["neighbourhood_median"][idx] = neighbourhood
        for position, (_, row), fallback in zip(idx, rows.iterrows(), neighbourhood):
            median, _ = comparable_median(train, row, market)
            if median is None:             # too few comparables: use the neighbourhood median instead
                median, used_fallback = fallback, used_fallback + 1
            predictions["comparable_median"][position] = median

    predictions["last_price"] = test["id"].map(train_price).to_numpy()   # reference only: the listing's own earlier price

    # Error table: every method on all test listings, and on test prices inside the training cut-offs.
    rows = []
    for method, predicted in predictions.items():
        for subset, mask in [("all", np.ones(len(test), bool)), (cutoff_label, in_cutoffs)]:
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
    results.to_csv(RESULTS / (prefix + "_results.csv"), index=False)
    by_room.to_csv(RESULTS / (prefix + "_by_room_type.csv"), index=False)
    if write_predictions:   # real prices for every test listing: ignored by git, rebuilt by this script
        pd.DataFrame({"id": test["id"], "room_type": test["room_type"], "actual": actual,
                      **{m: np.round(p, 2) for m, p in predictions.items()}}).to_csv(
            RESULTS / (prefix + "_predictions.csv"), index=False)

    cap_line = []
    if price_cap is not None:
        cap_line = ["- Prices above $%s were dropped as placeholders: %d training and %d test short-stay rows"
                    % (format(price_cap, ","), capped["train"], capped["test"])]
    summary = [
        "# Pricing backtest: train %s -> test %s" % (train_label, test_label),
        "",
        "Written by `uv run python -m %s`. Do not edit by hand." % command,
        "",
        "Price definition: `%s`. Never compared with another kind of price." % train_table["price_definition"].iloc[0],
        "",
        "- Held out: test listings were split into %d folds. Each fold was predicted by models and medians trained on"
        " the other listings only, so no listing is in its own training data." % folds,
        *cap_line,
        "- Training listings per fold (short stays, extreme prices trimmed): %d to %d" % (min(train_sizes), max(train_sizes)),
        "- Training price cut-offs (1st and 99th percentile): $%.2f and $%.2f" % (cut_low, cut_high),
        "- Test listings (short stays in %s that also had a short-stay price in %s): %d" % (test_label, train_label, len(test)),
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
    (RESULTS / (prefix + "_summary.md")).write_text("\n".join(summary))
    return "\n".join(summary)


def main():
    """The 2026 backtest: June 24 -> September 19, 2026."""
    print(run_backtest(TRAIN_SNAPSHOT, TEST_SNAPSHOT, "June 24, 2026", "September 19, 2026", "backtest",
                       cutoff_label="within_june_cutoffs"))


if __name__ == "__main__":
    main()
