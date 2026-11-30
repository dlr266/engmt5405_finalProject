# evals

Test cases, hand labels, and evaluation results by run go here. Owner: Ziling Yan.

## Checker test set (issue #19)

`checker_eval.py` builds 20 clean agent results and 20 with one planted error, runs the checker on each,
and records the two rates:

- catch rate: planted errors the checker catches
- false flag rate: clean results the checker flags by mistake

Run it (no API key needed):

    uv run python -m evals.checker_eval

The rates are written to `results/checker_eval_summary.md`, and every case to `results/checker_eval_cases.csv`.
The checker was fixed while looking at those 40 cases, so they are not a fresh test. A held-out set is also run:
60 real market, investment and reviews results and 6 errors planted in them, none of which the checker was tuned on.
Their rates are reported separately in the same summary.

`tests/test_checker_eval.py` runs the same set on every pull request, so a drop in either rate fails the tests.
Changes made because of this test set are in `docs/eval_changelog.md`.

## Project evaluation table

`summary_table.py` collects every module's evaluation results into one table for the final report:
the pricing backtests for 2026 and the two 2025 periods, the review scoring, the checker test set, the market comparable-set review,
the investment sensitivity table, and a run of every demo listing through the whole workflow.
A module whose results are not on main yet shows "not available yet" instead of a number.

    uv run python -m evals.summary_table

It writes `results/evaluation_summary.md` and `results/evaluation_summary.csv`. Rerun it after each merge.
