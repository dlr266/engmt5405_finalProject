# Pricing backtest: train June 24, 2026 -> test September 19, 2026

Written by `uv run python -m models.backtest`. Do not edit by hand.

- Training listings (June short stays, prices between $50.00 and $1726.64): 5194
- Test listings (September short stays that also had a June short-stay price): 4724
- Comparable median fell back to the neighbourhood median for 529 listings (too few comparables)
- Price range: 10% to 90% quantile of out-of-fold errors
- `last_price` is a reference only. A new listing has no earlier price.

## Errors (USD per night)

| method | test_set | n | mae | rmse | median_abs_pct_error | range_coverage_pct |
|---|---|---|---|---|---|---|
| ridge | all | 4724 | 107.02 | 294.69 | 25.54 | 79.06 |
| ridge | within_june_cutoffs | 4658 | 93.1 | 154.85 | 25.08 | 79.97 |
| gradient_boosting | all | 4724 | 98.0 | 283.9 | 22.66 | 80.42 |
| gradient_boosting | within_june_cutoffs | 4658 | 83.29 | 128.33 | 22.34 | 81.19 |
| neighbourhood_median | all | 4724 | 139.71 | 349.02 | 32.12 | nan |
| neighbourhood_median | within_june_cutoffs | 4658 | 120.81 | 196.35 | 31.54 | nan |
| comparable_median | all | 4724 | 123.64 | 328.3 | 27.32 | nan |
| comparable_median | within_june_cutoffs | 4658 | 105.71 | 172.67 | 26.87 | nan |
| last_price | all | 4724 | 89.13 | 200.65 | 15.63 | nan |
| last_price | within_june_cutoffs | 4658 | 82.52 | 163.2 | 15.61 | nan |

## Error by room type (gradient_boosting model)

| room_type | n | mae | rmse | median_abs_pct_error | baseline_mae |
|---|---|---|---|---|---|
| Entire home/apt | 3775 | 110.35 | 312.11 | 23.25 | 157.43 |
| Hotel room | 46 | 119.68 | 156.27 | 22.27 | 186.84 |
| Private room | 887 | 45.14 | 115.56 | 19.63 | 63.83 |
| Shared room | 16 | 52.59 | 56.51 | 98.39 | 31.34 |
