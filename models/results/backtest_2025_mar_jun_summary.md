# Pricing backtest: train March 11, 2025 -> test June 17, 2025

Written by `uv run python -m models.backtest_2025`. Do not edit by hand.

Price definition: `base_nightly_price_2025`. Never compared with another kind of price.

- Held out: test listings were split into 5 folds. Each fold was predicted by models and medians trained on the other listings only, so no listing is in its own training data.
- Prices above $5,000 were dropped as placeholders: 3 training and 59 test short-stay rows
- Training listings per fold (short stays, extreme prices trimmed): 4193 to 4197
- Training price cut-offs (1st and 99th percentile): $29.00 and $1258.75
- Test listings (short stays in June 17, 2025 that also had a short-stay price in March 11, 2025): 4047
- Comparable median fell back to the neighbourhood median for 565 listings (too few comparables)
- Price range: 10% to 90% quantile of out-of-fold errors
- `last_price` is a reference only. A new listing has no earlier price.

## Errors (USD per night)

| method | test_set | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|---|
| ridge | all | 4047 | 91.51 | 225.23 | 25.91 | 73.83 |
| ridge | within_train_cutoffs | 3962 | 74.46 | 132.84 | 25.4 | 74.86 |
| gradient_boosting | all | 4047 | 91.05 | 232.06 | 24.75 | 72.82 |
| gradient_boosting | within_train_cutoffs | 3962 | 71.08 | 124.96 | 24.12 | 74.1 |
| neighbourhood_median | all | 4047 | 128.9 | 311.27 | 32.3 | nan |
| neighbourhood_median | within_train_cutoffs | 3962 | 101.83 | 181.77 | 31.42 | nan |
| comparable_median | all | 4047 | 111.53 | 273.05 | 28.75 | nan |
| comparable_median | within_train_cutoffs | 3962 | 88.39 | 156.73 | 28.12 | nan |
| last_price | all | 4047 | 65.39 | 158.34 | 19.15 | nan |
| last_price | within_train_cutoffs | 3962 | 55.65 | 111.59 | 19.03 | nan |

## Error by room type (gradient_boosting model)

| room_type | n | mae | rmse | median_abs_pct_error | baseline_mae |
|---|---|---|---|---|---|
| Entire home/apt | 3152 | 106.52 | 253.48 | 25.91 | 152.73 |
| Hotel room | 25 | 199.57 | 269.27 | 32.38 | 291.1 |
| Private room | 832 | 32.72 | 127.75 | 21.6 | 38.88 |
| Shared room | 38 | 13.81 | 25.25 | 10.33 | 16.11 |
