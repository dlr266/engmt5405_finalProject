# Pricing backtest: train June 24, 2026 -> test September 19, 2026

Written by `uv run python -m models.backtest`. Do not edit by hand.

Price definition: `quote_per_night_2026`. Never compared with another kind of price.

- Held out: test listings were split into 5 folds. Each fold was predicted by models and medians trained on the other listings only, so no listing is in its own training data.
- Training listings per fold (short stays, extreme prices trimmed): 4267 to 4272
- Training price cut-offs (1st and 99th percentile): $50.00 and $1726.64
- Test listings (short stays in September 19, 2026 that also had a short-stay price in June 24, 2026): 4724
- Comparable median fell back to the neighbourhood median for 636 listings (too few comparables)
- Price range: 10% to 90% quantile of out-of-fold errors
- `last_price` is a reference only. A new listing has no earlier price.

## Errors (USD per night)

| method | test_set | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|---|
| ridge | all | 4724 | 108.08 | 295.63 | 26.09 | 78.75 |
| ridge | within_june_cutoffs | 4658 | 94.13 | 156.23 | 25.67 | 79.63 |
| gradient_boosting | all | 4724 | 103.69 | 289.7 | 24.25 | 77.96 |
| gradient_boosting | within_june_cutoffs | 4658 | 88.49 | 135.63 | 23.89 | 78.75 |
| neighbourhood_median | all | 4724 | 141.9 | 349.84 | 32.94 | nan |
| neighbourhood_median | within_june_cutoffs | 4658 | 123.01 | 197.79 | 32.51 | nan |
| comparable_median | all | 4724 | 125.96 | 331.29 | 27.83 | nan |
| comparable_median | within_june_cutoffs | 4658 | 107.8 | 175.06 | 27.37 | nan |
| last_price | all | 4724 | 89.13 | 200.65 | 15.63 | nan |
| last_price | within_june_cutoffs | 4658 | 82.52 | 163.2 | 15.61 | nan |

## Error by room type (gradient_boosting model)

| room_type | n | mae | rmse | median_abs_pct_error | baseline_mae |
|---|---|---|---|---|---|
| Entire home/apt | 3775 | 116.2 | 318.13 | 24.9 | 159.37 |
| Hotel room | 46 | 131.34 | 169.97 | 29.47 | 187.9 |
| Private room | 887 | 49.71 | 121.13 | 21.24 | 67.14 |
| Shared room | 16 | 65.84 | 70.91 | 129.1 | 32.3 |
