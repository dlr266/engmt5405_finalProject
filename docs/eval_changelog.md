# Evaluation changelog

Record each change made in response to testing, feedback, or an observed failure.
Give the measure before and after, so the effect is clear.

| Date | Owner | What we saw | What we changed | Measure before | Measure after |
|---|---|---|---|---|---|
| 2026-11-15 | David Reeves | The public data has no price for each night. The 2026 price is a quote for one sampled stay. | Pricing design changed: base price from the quote, a weekend adjustment estimated from listings quoted on different dates, and a hand-collected check. | Not applicable | Not applicable |
| 2026-11-19 | Narain | Backtest (train 2026-06-24, test 2026-09-19, 4,724 listings): gradient boosting beat ridge on every measure. | Pricing model_type changed from ridge to gradient_boosting in config/decisions.toml. | Ridge MAE $107.02, RMSE $294.69, 80% range coverage 79.1% | Gradient boosting MAE $98.00, RMSE $283.90, range coverage 80.4% |
