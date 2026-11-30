# Pricing backtest: train June 17, 2025 -> test September 22, 2025

Written by `uv run python -m models.backtest_2025`. Do not edit by hand.

Price definition: `base_nightly_price_2025`. Never compared with another kind of price.

- Held out: test listings were split into 5 folds. Each fold was predicted by models and medians trained on the other listings only, so no listing is in its own training data.
- Prices above $5,000 were dropped as placeholders: 59 training and 74 test short-stay rows
- Training listings per fold (short stays, extreme prices trimmed): 4114 to 4121
- Training price cut-offs (1st and 99th percentile): $31.00 and $1645.20
- Test listings (short stays in September 22, 2025 that also had a short-stay price in June 17, 2025): 4217
- Comparable median fell back to the neighbourhood median for 570 listings (too few comparables)
- Price range: 10% to 90% quantile of out-of-fold errors
- `last_price` is a reference only. A new listing has no earlier price.

## Errors (USD per night)

| method | test_set | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|---|
| ridge | all | 4217 | 81.01 | 382.49 | 25.72 | 81.31 |
| ridge | within_train_cutoffs | 4159 | 77.76 | 375.5 | 25.43 | 81.87 |
| gradient_boosting | all | 4217 | 68.33 | 146.78 | 23.74 | 84.02 |
| gradient_boosting | within_train_cutoffs | 4159 | 63.33 | 109.48 | 23.42 | 84.73 |
| neighbourhood_median | all | 4217 | 102.64 | 224.76 | 34.85 | nan |
| neighbourhood_median | within_train_cutoffs | 4159 | 94.48 | 170.07 | 34.25 | nan |
| comparable_median | all | 4217 | 86.54 | 192.45 | 27.55 | nan |
| comparable_median | within_train_cutoffs | 4159 | 79.73 | 145.44 | 27.16 | nan |
| last_price | all | 4217 | 54.44 | 164.06 | 13.82 | nan |
| last_price | within_train_cutoffs | 4159 | 52.08 | 148.87 | 13.85 | nan |

## Error by room type (gradient_boosting model)

| room_type | n | mae | rmse | median_abs_pct_error | baseline_mae |
|---|---|---|---|---|---|
| Entire home/apt | 3448 | 78.04 | 161.03 | 24.34 | 118.1 |
| Hotel room | 15 | 96.09 | 120.7 | 27.98 | 177.6 |
| Private room | 735 | 23.3 | 40.37 | 21.33 | 30.7 |
| Shared room | 19 | 25.59 | 34.8 | 35.63 | 21.74 |
