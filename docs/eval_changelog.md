# Evaluation changelog

Record each change made in response to testing, feedback, or an observed failure.
Give the measure before and after, so the effect is clear.

| Date | Owner | What we saw | What we changed | Measure before | Measure after |
|---|---|---|---|---|---|
| 2026-11-15 | David Reeves | The public data has no price for each night. The 2026 price is a quote for one sampled stay. | Pricing design changed: base price from the quote, a weekend adjustment estimated from listings quoted on different dates, and a hand-collected check. | Not applicable | Not applicable |
| 2026-11-19 | Narain | Backtest (train 2026-06-24, test 2026-09-19, 4,724 listings): gradient boosting beat ridge on every measure. | Pricing model_type changed from ridge to gradient_boosting in config/decisions.toml. | Ridge MAE $107.02, RMSE $294.69, 80% range coverage 79.1% | Gradient boosting MAE $98.00, RMSE $283.90, range coverage 80.4% |
| 2026-11-20 | Ziling Yan | Ran the checker on the real pricing results for the 20 demo listings. It flagged 18 clean results because it did not recognise the calculation "value as listed" and rejected whole-dollar rounding on small numbers. | The checker reads the first word of a calculation ("value as listed" is "value") and accepts rounding when it changes the number by a small share. | False flag rate 18 of 20 (90%) | False flag rate 0 of 20 (0%) |
| 2026-11-20 | Ziling Yan | Checker test set: a changed number in the advice text ($279 instead of $242) passed, because it was within 1% of another evidence number ($278). | Numbers in the advice text must equal an evidence number exactly or after rounding. The 1% tolerance now applies only to recomputed numbers. | Catch rate 19 of 20 (95%) | Catch rate 20 of 20 (100%) |
| 2026-11-21 | Jiwon Park | Repeated calendar loading and processing slowed market analysis. | Cached calendar monthly aggregates, with invalidation when the source file changes. Measured market.run on listing 31630602 with curated data across five paired runs; outputs were identical in every pair. | Cache cleared before each run: median 4.261 seconds | Cache reused in the same process: median 0.175 seconds; 95.9% reduction |