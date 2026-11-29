# Month factor and 2025 backtests (task F5)

Written by `uv run python -m models.backtest_2025`. Do not edit by hand.

2025 files hold the host's base nightly price (`base_nightly_price_2025`), not a quoted stay. Nothing here is compared with or pooled into a 2026 price.

## Month factor

Same listings in all three snapshots, short stays (minimum stay of 7 nights or fewer) with a price in each: 3453 listings. Prices above $5,000 were dropped as placeholders (March 11, 2025: 3, June 17, 2025: 59, September 22, 2025: 74).

A factor is the listing's price in that month relative to its own average over the three months (median over listings). A month more than 3% below 1 is marked slower. The interval is a 95% bootstrap interval over listings.

| snapshot | listings | month_factor | interval_low | interval_high | slower_month |
|---|---|---|---|---|---|
| March 11, 2025 | 3453 | 0.9348 | 0.9289 | 0.9411 | True |
| June 17, 2025 | 3453 | 1.0839 | 1.0779 | 1.0904 | False |
| September 22, 2025 | 3453 | 0.9829 | 0.977 | 0.9876 | False |

Slower month(s): March 11, 2025.

Median change for the same listings:

| from | to | median_change_pct | share_unchanged_pct |
|---|---|---|---|
| March 11, 2025 | June 17, 2025 | 16.0 | 6.1 |
| June 17, 2025 | September 22, 2025 | -8.4 | 8.6 |

Limits: three months only, so this marks March, June and September 2025, not every month. Base prices are what hosts set, not what guests paid, and many hosts let Airbnb change the price by date.

## Backtests

Full tables: `backtest_2025_mar_jun_summary.md` and `backtest_2025_jun_sep_summary.md` in this folder.

### March 11, 2025 -> June 17, 2025

| method | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|
| ridge | 4047 | 91.51 | 225.23 | 25.91 | 73.83 |
| gradient_boosting | 4047 | 91.05 | 232.06 | 24.75 | 72.82 |
| neighbourhood_median | 4047 | 128.9 | 311.27 | 32.3 | nan |
| comparable_median | 4047 | 111.53 | 273.05 | 28.75 | nan |
| last_price | 4047 | 65.39 | 158.34 | 19.15 | nan |

### June 17, 2025 -> September 22, 2025

| method | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|
| ridge | 4217 | 81.01 | 382.49 | 25.72 | 81.31 |
| gradient_boosting | 4217 | 68.33 | 146.78 | 23.74 | 84.02 |
| neighbourhood_median | 4217 | 102.64 | 224.76 | 34.85 | nan |
| comparable_median | 4217 | 86.54 | 192.45 | 27.55 | nan |
| last_price | 4217 | 54.44 | 164.06 | 13.82 | nan |
