# Weekend adjustment and nightly rates (task 5.2)

Written by `uv run python -m models.weekend`. Do not edit by hand.

## Weekend effect

Fitted on 5268 short-stay quotes from the 2026-09-19 snapshot. Weekend nights: Friday and Saturday.

- Slope in log price: 0.397 (standard error 0.019)
- An all-weekend stay is priced 48.7% above an all-weekday stay (95% interval 43.3% to 54.4%)
- Slope in each of the 5 held-out folds: 0.414, 0.428, 0.367, 0.391, 0.402
- Same listings, June vs September quotes (4597 listings, 1268 with a different weekend share): slope 0.472 (standard error 0.012), an all-weekend stay 60.3% above an all-weekday one. Comparing each listing with itself gives a similar effect, so it is not explained by different kinds of listings being quoted on weekends.
- Limit: the quotes are for summer and early-fall stays starting a few days after each snapshot. The hand-collected December prices (below) show a much smaller weekend premium, so the adjustment may overstate weekend prices for stays booked further ahead or outside peak season.

## Held-out test

Each fold is predicted by a model and weekend effect fitted on the other folds only.
Bias is the median of (predicted / actual - 1). Above 0 means the model prices that group too high.

| quoted stay | listings | mae_without | mae_with | median_bias_without_pct | median_bias_with_pct |
|---|---|---|---|---|---|
| all stays | 5268 | 76.7 | 73.14 | 1.9 | 1.5 |
| no weekend nights | 4557 | 71.04 | 70.32 | 4.6 | 1.3 |
| some weekend nights | 543 | 93.17 | 80.8 | -12.6 | 2.7 |
| only weekend nights | 168 | 176.79 | 124.98 | -30.8 | 0.4 |

## Check against hand-collected Airbnb prices

| night | listings | MAE (USD) | median % error |
|---|---|---|---|
| weekday | 15 | 67.11 | 19.6 |
| weekend | 11 | 67.79 | 35.2 |
Hand-collected weekend / weekday price, median over 11 listings: 1.099

## Nightly rate table

Saved as `models/results/nightly_rates.csv` (85 rows: 40 modeled, 45 observed).
