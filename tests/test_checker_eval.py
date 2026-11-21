"""The checker test set (issue #19) keeps its two rates. Owner: Ziling Yan.

If a change to the checker or to an agent makes these fail, look at evals/results/checker_eval_cases.csv
after running `uv run python -m evals.checker_eval`, and record the change in docs/eval_changelog.md.
"""
from evals.checker_eval import evaluate


def test_checker_test_set_rates():
    table, summary = evaluate()
    assert summary["planted"] == 20 and summary["clean"] == 20
    assert summary["catch_rate"] >= 0.95, table[(table["kind"] == "planted") & ~table["flagged"]]
    assert summary["false_flag_rate"] == 0, table[(table["kind"] == "clean") & table["flagged"]]
