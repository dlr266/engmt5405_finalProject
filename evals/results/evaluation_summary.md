# Airbnb360 evaluation summary

Made by `uv run python -m evals.summary_table`. Do not edit by hand; rerun it after a merge.

| Module | Measure | Result | Compared with | Source | Note |
|---|---|---|---|---|---|
| Pricing | Mean absolute error, USD per night | $103.69 | $141.90 for the neighbourhood median | models/results/backtest_results.csv | June 2026 prices predict September 2026 prices, 4724 listings, gradient_boosting model. The listing's own June price misses by $89.13, but a new listing has no earlier price |
| Pricing | Median absolute error, % of price | 24.3% | 32.9% for the neighbourhood median | models/results/backtest_results.csv |  |
| Pricing | Share of real prices inside the suggested range | 78.0% | aim is 80%, the range is the 10% to 90% error band | models/results/backtest_results.csv |  |
| Pricing | Mean absolute error, 2025 March to June, USD per night | $91.05 | $128.90 for the neighbourhood median | models/results/backtest_2025_mar_jun_results.csv | March 2025 prices predict June 2025 prices, 4047 listings. Range coverage 72.8%. The listing's own earlier price misses by $65.39, but a new listing has no earlier price |
| Pricing | Mean absolute error, 2025 June to September, USD per night | $68.33 | $102.64 for the neighbourhood median | models/results/backtest_2025_jun_sep_results.csv | June 2025 prices predict September 2025 prices, 4217 listings. Range coverage 84.0%. The listing's own earlier price misses by $54.44, but a new listing has no earlier price |
| Reviews | Complaint category F1, average over 8 categories | 0.965 | lowest category 0.909 (cleanliness) | evals/reviews/human_evaluation/ | 199 reviews scored. References are AI-assisted labels reviewed by a person, not independent ground truth |
| Reviews | Sentiment accuracy | 98.0% |  | evals/reviews/human_evaluation/ | References are AI-assisted labels reviewed by a person, not independent ground truth |
| Reviews | Reviews the model classified | 99.0% | 2 abstained | evals/reviews/human_evaluation/ |  |
| Checker | Planted errors caught | 20 of 20 (100%) |  | evals/results/checker_eval_summary.md | 10 error types, each planted twice in real pricing results |
| Checker | Clean results flagged by mistake | 0 of 20 (0%) |  | evals/results/checker_eval_summary.md | Pricing results only. The checker was fixed while looking at these 40 cases, so this is not a fresh test |
| Checker | Held-out clean results flagged by mistake | 0 of 60 (0%) |  | evals/results/checker_eval_summary.md | Real market, investment and reviews results the checker was never tuned on |
| Checker | Held-out planted errors caught | 6 of 6 (100%) |  | evals/results/checker_eval_summary.md | Errors planted in market and reviews results after the fixes, with no checker change. Small sample |
| Market | Comparable sets judged usable for market context | 13 of 20 | 5 insufficient, 2 unsuitable for direct comparison | docs/market_validation.md | A judgment assisted by ChatGPT on the demo listings, not an accuracy score |
| Investment | Modeled monthly cash flow, base case | -$103.93 | -$261.74 to +$75.93 when one input changes | docs/investment_compliance_sensitivity.md | Example listing, assumed 58% occupancy, 6 one-at-a-time input changes. A scenario, not booking income |
| Investment | Chicago rules shown with an official link | 3 of 3 marked informational |  | docs/investment_compliance_sensitivity.md | Does not check the City registry or the exact address |
| Whole workflow | Demo listings run without an error | 20 of 20 |  | src/graph/build_graph.py | Sample data, no API key |
| Whole workflow | Checker status over the demo listings | FLAG 20 |  | src/graph/build_graph.py | All four agents are real |
