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
`tests/test_checker_eval.py` runs the same set on every pull request, so a drop in either rate fails the tests.
Changes made because of this test set are in `docs/eval_changelog.md`.
