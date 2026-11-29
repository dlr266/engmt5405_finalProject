"""Task F5: the month factor and the two 2025 backtests. Owner: Narain.

    uv run python -m src.data_pipeline.build      # once: builds the three 2025 tables
    uv run python -m models.backtest_2025

1. Month factor from the March, June and September 2025 snapshots (models/seasonality.py).
2. Backtests March -> June 2025 and June -> September 2025, with the same held-out method as the 2026 backtest.
   Prices above price_cap_2025 are dropped first: the June and September files hold placeholder prices.

Only 2025 tables are read here. 2025 and 2026 prices are never compared or pooled.
Writes models/results/month_factor_2025.md (summary), month_factor_2025.csv and backtest_2025_*.
"""
import pandas as pd

from models.backtest import RESULTS, markdown_table, run_backtest
from models.seasonality import median_changes, month_factors, panel_of_prices
from src.common.config import load_settings
from src.common.data import load_table

SNAPSHOTS = {"2025-03-11": "March 11, 2025", "2025-06-17": "June 17, 2025", "2025-09-22": "September 22, 2025"}


def main():
    pricing = load_settings()["pricing"]
    cap = pricing["price_cap_2025"]
    tables = {label: load_table("listings_" + snapshot) for snapshot, label in SNAPSHOTS.items()}

    panel, dropped = panel_of_prices(tables, cap)
    factors = month_factors(panel, pricing["slow_month_threshold"], pricing["bootstrap_samples"], pricing["random_seed"])
    changes = median_changes(panel)
    RESULTS.mkdir(exist_ok=True)
    factors.to_csv(RESULTS / "month_factor_2025.csv", index=False)

    names = list(SNAPSHOTS)
    pairs = [(names[0], names[1], "backtest_2025_mar_jun"), (names[1], names[2], "backtest_2025_jun_sep")]
    backtests = [run_backtest("listings_" + a, "listings_" + b, SNAPSHOTS[a], SNAPSHOTS[b], prefix, price_cap=cap,
                              command="models.backtest_2025")
                 for a, b, prefix in pairs]

    slower = [row.snapshot for row in factors.itertuples() if row.slower_month]
    summary = [
        "# Month factor and 2025 backtests (task F5)",
        "",
        "Written by `uv run python -m models.backtest_2025`. Do not edit by hand.",
        "",
        "2025 files hold the host's base nightly price (`base_nightly_price_2025`), not a quoted stay. "
        "Nothing here is compared with or pooled into a 2026 price.",
        "",
        "## Month factor",
        "",
        "Same listings in all three snapshots, short stays (minimum stay of 7 nights or fewer) with a price in each: "
        "%d listings. Prices above $%s were dropped as placeholders (%s)."
        % (len(panel), format(cap, ","), ", ".join("%s: %d" % (k, v) for k, v in dropped.items())),
        "",
        "A factor is the listing's price in that month relative to its own average over the three months "
        "(median over listings). A month more than %d%% below 1 is marked slower. The interval is a 95%% bootstrap "
        "interval over listings." % round(pricing["slow_month_threshold"] * 100),
        "",
        markdown_table(factors),
        "",
        "Slower month(s): %s." % (", ".join(slower) if slower else "none"),
        "",
        "Median change for the same listings:",
        "",
        markdown_table(changes),
        "",
        "Limits: three months only, so this marks March, June and September 2025, not every month. "
        "Base prices are what hosts set, not what guests paid, and many hosts let Airbnb change the price by date.",
        "",
        "## Backtests",
        "",
        "Full tables: `backtest_2025_mar_jun_summary.md` and `backtest_2025_jun_sep_summary.md` in this folder.",
        "",
    ]
    for (a, b, prefix) in pairs:
        table = pd.read_csv(RESULTS / (prefix + "_results.csv"))
        table = table[table["test_set"] == "all"][["method", "n", "mae", "rmse", "median_abs_pct_error", "range_coverage_pct"]]
        summary += ["### %s -> %s" % (SNAPSHOTS[a], SNAPSHOTS[b]), "", markdown_table(table.round(2)), ""]
    (RESULTS / "month_factor_2025.md").write_text("\n".join(summary))
    print("\n".join(summary))


if __name__ == "__main__":
    main()
