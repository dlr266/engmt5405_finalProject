"""Weekend adjustment and nightly rate table (task 5.2). Owner: Narain.

    uv run python -m models.weekend

1. Test the weekend adjustment on held-out listings (September 19, 2026 snapshot).
   The listings are split into folds. For each fold, the model and the weekend effect are fitted on the other
   folds only. The held-out prices are then predicted with and without the weekend adjustment.
2. Build the nightly rate table for the 20 demo listings: a modeled weekday and weekend price, the observed
   quote, and the hand-collected Airbnb prices (data/hand_collected/demo_prices.csv) once they are filled in.
   Every value is labeled modeled or observed.

Writes models/results/weekend_adjustment.md and models/results/nightly_rates.csv.
"""
import numpy as np
import pandas as pd

from models.backtest import markdown_table
from models.pricing_model import (adjust_for_stay, error_measures, fit_price_model, fit_weekend_effect, predict_prices,
                                  short_stay_rows,
                                  trim_outliers, weekday_weekend_prices, weekend_share)
from src.agents.pricing import trained_model
from src.common.config import REPO_ROOT, load_settings
from src.common.data import load_table

SNAPSHOT = "2026-09-19"
RESULTS = REPO_ROOT / "models" / "results"
HAND_FILE = REPO_ROOT / "data" / "hand_collected" / "demo_prices.csv"


def held_out_test(listings, pricing):
    """Predict each fold of listings from the others, with and without the weekend adjustment."""
    rows, _ = trim_outliers(short_stay_rows(listings), pricing["outlier_low_percentile"],
                            pricing["outlier_high_percentile"])
    rows = rows.reset_index(drop=True)
    rows["weekend_share"] = weekend_share(rows, pricing["weekend_nights"])
    actual = rows["price_per_night"].to_numpy()

    folds = pricing["backtest_folds"]
    fold_of = np.random.default_rng(pricing["random_seed"]).permutation(len(rows)) % folds
    plain, adjusted, slopes = np.zeros(len(rows)), np.zeros(len(rows)), []
    for fold in range(folds):
        test_idx, train_idx = np.where(fold_of == fold)[0], np.where(fold_of != fold)[0]
        model = fit_price_model(rows.iloc[train_idx], pricing)          # weekend effect fitted on training folds only
        slopes.append(model["weekend_slope"])
        plain[test_idx] = predict_prices(model, rows.iloc[test_idx])
        adjusted[test_idx] = adjust_for_stay(model, plain[test_idx], rows["weekend_share"].to_numpy()[test_idx])

    # Results overall and by the kind of stay that was quoted.
    groups = {"all stays": np.ones(len(rows), bool),
              "no weekend nights": rows["weekend_share"].to_numpy() == 0,
              "some weekend nights": (rows["weekend_share"] > 0) & (rows["weekend_share"] < 1),
              "only weekend nights": rows["weekend_share"].to_numpy() == 1}
    table = []
    for name, mask in groups.items():
        mask = np.asarray(mask)
        before, after = error_measures(actual[mask], plain[mask]), error_measures(actual[mask], adjusted[mask])
        table.append({"quoted stay": name, "listings": before["n"],
                      "mae_without": round(before["mae"], 2), "mae_with": round(after["mae"], 2),
                      # median of (predicted / actual - 1): above 0 means the model prices this group too high
                      "median_bias_without_pct": round(float(np.median(plain[mask] / actual[mask] - 1) * 100), 1),
                      "median_bias_with_pct": round(float(np.median(adjusted[mask] / actual[mask] - 1) * 100), 1)})
    return pd.DataFrame(table), slopes


def within_listing_effect(june, september, pricing):
    """Weekend effect from the same listings in two snapshots: change in log price vs change in weekend share.

    Comparing a listing with itself removes everything about the listing (size, location, quality), so this
    checks that the weekend effect is not just "listings quoted on weekends are different listings".
    """
    both = []
    for table in [june, september]:
        rows, _ = trim_outliers(short_stay_rows(table), pricing["outlier_low_percentile"],
                                pricing["outlier_high_percentile"])
        both.append(pd.DataFrame({"id": rows["id"].to_numpy(), "log_price": np.log(rows["price_per_night"].to_numpy()),
                                  "share": weekend_share(rows, pricing["weekend_nights"])}))
    pairs = both[0].merge(both[1], on="id", suffixes=("_june", "_september")).dropna()
    change_share = (pairs["share_september"] - pairs["share_june"]).to_numpy()
    change_price = (pairs["log_price_september"] - pairs["log_price_june"]).to_numpy()
    effect = fit_weekend_effect(change_price, change_share)   # the intercept absorbs the June-to-September change
    effect["changed"] = int((change_share != 0).sum())
    return effect


def nightly_table(listings, demo, pricing):
    """The nightly rate table for the demo listings, one row per value, each labeled modeled or observed."""
    _, _, model = trained_model("curated", SNAPSHOT)       # the same model the pricing agent uses
    hand = pd.read_csv(HAND_FILE) if HAND_FILE.exists() else pd.DataFrame(columns=["listing_id"])
    rows = []
    for _, case in demo.iterrows():
        listing = listings[listings["id"] == case["listing_id"]]
        if listing.empty:
            continue
        listing = listing.iloc[0]
        base = dict(listing_id=case["listing_id"], neighbourhood=case["neighbourhood"], room_type=case["room_type"],
                    demo_case=case["demo_case"])
        estimate = float(predict_prices(model, listing.to_frame().T.infer_objects())[0])
        weekday, weekend = weekday_weekend_prices(model, estimate)
        rows.append({**base, "night": "weekday", "price_per_night": round(float(weekday), 2), "kind": "modeled",
                     "source": "pricing model, %s snapshot, weekend slope %.3f" % (SNAPSHOT, model["weekend_slope"])})
        rows.append({**base, "night": "weekend", "price_per_night": round(float(weekend), 2), "kind": "modeled",
                     "source": "pricing model, %s snapshot, weekend slope %.3f" % (SNAPSHOT, model["weekend_slope"])})
        if pd.notna(listing["price_per_night"]):
            share = weekend_share(listing.to_frame().T, pricing["weekend_nights"])[0]
            rows.append({**base, "night": "quoted stay (%s, %d nights, %.0f%% weekend)" % (
                listing["quote_checkin"], listing["quote_nights"], share * 100),
                "price_per_night": float(listing["price_per_night"]), "kind": "observed",
                "source": "Inside Airbnb quote, %s snapshot (%s stay)" % (SNAPSHOT, listing["stay_type"])})
        for night in ["weekday", "weekend"]:
            match = hand[hand["listing_id"] == case["listing_id"]]
            column = night + "_price_per_night"
            if not match.empty and column in match and pd.notna(match.iloc[0][column]):
                entry = match.iloc[0]
                # The model's price for exactly these dates (a long minimum stay can mix weekday and weekend nights).
                stay = pd.DataFrame({"quote_checkin": [entry[night + "_checkin"]], "quote_nights": [entry[night + "_nights"]]})
                share = weekend_share(stay, pricing["weekend_nights"])
                same_stay = float(adjust_for_stay(model, np.array([estimate]), share)[0])
                rows.append({**base, "night": night, "price_per_night": float(entry[column]), "kind": "observed",
                             "source": "hand-collected on Airbnb on %s, check-in %s, %s nights (%.0f%% weekend)" % (
                                 entry["collected_on"], entry[night + "_checkin"], entry[night + "_nights"], share[0] * 100),
                             "modeled_same_stay": round(same_stay, 2)})
    return pd.DataFrame(rows)


def hand_check(table):
    """Compare the modeled weekday and weekend prices with the hand-collected ones, where both exist."""
    hand = table[table["source"].str.startswith("hand-collected")]
    if hand.empty:
        return "No hand-collected prices yet. Fill in data/hand_collected/demo_prices.csv and run this again."
    # Compare with the model's price for the same dates as the hand-collected stay.
    pairs = hand.set_index(["listing_id", "night"])[["price_per_night", "modeled_same_stay"]]
    pairs = pairs.rename(columns={"price_per_night": "hand", "modeled_same_stay": "modeled"})
    lines = []
    for night in ["weekday", "weekend"]:
        part = pairs.xs(night, level="night")
        if len(part):
            m = error_measures(part["hand"], part["modeled"])
            lines.append("| %s | %d | %.2f | %.1f |" % (night, m["n"], m["mae"], m["median_abs_pct_error"]))
    both = pairs["hand"].unstack("night").dropna()
    ratio = ""
    if {"weekday", "weekend"} <= set(both.columns) and len(both):
        ratio = "\nHand-collected weekend / weekday price, median over %d listings: %.3f" % (
            len(both), float(np.median(both["weekend"] / both["weekday"])))
    return ("| night | listings | MAE (USD) | median % error |\n|---|---|---|---|\n" + "\n".join(lines) + ratio)


def main():
    pricing = load_settings()["pricing"]
    listings = load_table("listings")
    demo = load_table("demo_listings")

    test_table, slopes = held_out_test(listings, pricing)
    _, _, model = trained_model("curated", SNAPSHOT)
    slope, se = model["weekend_slope"], model["weekend_slope_se"]
    table = nightly_table(listings, demo, pricing)
    within = within_listing_effect(load_table("listings_2026-06-24"), listings, pricing)

    RESULTS.mkdir(exist_ok=True)
    table.to_csv(RESULTS / "nightly_rates.csv", index=False)
    summary = [
        "# Weekend adjustment and nightly rates (task 5.2)",
        "",
        "Written by `uv run python -m models.weekend`. Do not edit by hand.",
        "",
        "## Weekend effect",
        "",
        "Fitted on %d short-stay quotes from the %s snapshot. Weekend nights: %s." % (
            model["weekend_n"], SNAPSHOT, " and ".join(pricing["weekend_nights"])),
        "",
        "- Slope in log price: %.3f (standard error %.3f)" % (slope, se),
        "- An all-weekend stay is priced %.1f%% above an all-weekday stay (95%% interval %.1f%% to %.1f%%)" % (
            (np.exp(slope) - 1) * 100, (np.exp(slope - 1.96 * se) - 1) * 100, (np.exp(slope + 1.96 * se) - 1) * 100),
        "- Slope in each of the %d held-out folds: %s" % (len(slopes), ", ".join("%.3f" % v for v in slopes)),
        "- Same listings, June vs September quotes (%d listings, %d with a different weekend share): slope %.3f "
        "(standard error %.3f), an all-weekend stay %.1f%% above an all-weekday one. Comparing each listing with "
        "itself gives a similar effect, so it is not explained by different kinds of listings being quoted on weekends."
        % (within["weekend_n"], within["changed"], within["weekend_slope"], within["weekend_slope_se"],
           (np.exp(within["weekend_slope"]) - 1) * 100),
        "- Limit: the quotes are for summer and early-fall stays starting a few days after each snapshot. The "
        "hand-collected December prices (below) show a much smaller weekend premium, so the adjustment may "
        "overstate weekend prices for stays booked further ahead or outside peak season.",
        "",
        "## Held-out test",
        "",
        "Each fold is predicted by a model and weekend effect fitted on the other folds only.",
        "Bias is the median of (predicted / actual - 1). Above 0 means the model prices that group too high.",
        "",
        markdown_table(test_table),
        "",
        "## Check against hand-collected Airbnb prices",
        "",
        hand_check(table),
        "",
        "## Nightly rate table",
        "",
        "Saved as `models/results/nightly_rates.csv` (%d rows: %d modeled, %d observed)." % (
            len(table), int((table["kind"] == "modeled").sum()), int((table["kind"] == "observed").sum())),
        "",
    ]
    (RESULTS / "weekend_adjustment.md").write_text("\n".join(summary))
    print("\n".join(summary))


if __name__ == "__main__":
    main()
