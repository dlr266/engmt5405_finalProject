# Airbnb360 evaluation summary

Made by `uv run python -m evals.summary_table`. Do not edit by hand; rerun it after a merge.

| Module | Measure | Result | Compared with | Source | Note |
|---|---|---|---|---|---|
| Pricing | Mean absolute error, USD per night | $98.00 | $139.71 for the neighbourhood median | models/results/backtest_results.csv | June 2026 prices predict September 2026 prices, 4724 listings, gradient_boosting model. The listing's own June price misses by $89.13, but a new listing has no earlier price |
| Pricing | Median absolute error, % of price | 22.7% | 32.1% for the neighbourhood median | models/results/backtest_results.csv |  |
| Pricing | Share of real prices inside the suggested range | 80.4% | aim is 80%, the range is the 10% to 90% error band | models/results/backtest_results.csv |  |
| Reviews | Complaint labels against reviewed labels | not available yet |  | evals/reviews/human_evaluation/ |  |
| Checker | Planted errors caught | 20 of 20 (100%) |  | evals/results/checker_eval_summary.md | 10 error types, each planted twice in real pricing results |
| Checker | Clean results flagged by mistake | 0 of 20 (0%) |  | evals/results/checker_eval_summary.md |  |
| Market | Evaluation | not available yet |  | src/agents/market.py | Add its result here when the owner records one |
| Investment | Evaluation | not available yet |  | src/agents/investment.py | Add its result here when the owner records one |
| Whole workflow | Demo listings run without an error | 20 of 20 |  | src/graph/build_graph.py | Sample data, no API key |
| Whole workflow | Checker status over the demo listings | FLAG 20 |  | src/graph/build_graph.py | Agents still placeholders: investment, market, reviews |
