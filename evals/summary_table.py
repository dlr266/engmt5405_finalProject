"""One evaluation table for the whole project. Owner: Ziling Yan.

Collects every module's evaluation results into one table for the final report.
A module whose results are not on main yet shows "not available yet" instead of a number,
so the table can be rebuilt at any time and fills in as modules are merged.

Run it (no API key needed):
    uv run python -m evals.summary_table
It writes evals/results/evaluation_summary.md and evals/results/evaluation_summary.csv.

Sources it reads:
- pricing: models/results/backtest_results.csv (Narain's backtest)
- reviews: evals/reviews/human_evaluation/summary.json and per_category.csv (Xinrui's scoring)
- checker: evals.checker_eval (the checker test set, issue #19)
- whole workflow: runs every demo listing through the graph on the sample data
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "evals" / "results"
NOT_YET = "not available yet"


def row(module, measure, result, compared_with, source, note=""):
    return {"Module": module, "Measure": measure, "Result": result, "Compared with": compared_with,
            "Source": source, "Note": note}


# ----- each module ---------------------------------------------------------------------

def last_price_note(table):
    """The listing's own June price is a stronger guess, but a new listing has none. Say so instead of hiding it."""
    if "last_price" not in table.index:
        return ""
    return " The listing's own June price misses by $%.2f, but a new listing has no earlier price" % (
        table.loc["last_price", "mae"])


def pricing_rows():
    path = ROOT / "models" / "results" / "backtest_results.csv"
    source = "models/results/backtest_results.csv"
    if not path.exists():
        return [row("Pricing", "Backtest error", NOT_YET, "", source)]
    table = pd.read_csv(path)
    table = table[table["test_set"] == "all"].set_index("method")
    model = "gradient_boosting" if "gradient_boosting" in table.index else table.index[0]
    best = table.loc[model]
    baseline = table.loc["neighbourhood_median"] if "neighbourhood_median" in table.index else None
    n = int(best["n"])
    rows = [
        row("Pricing", "Mean absolute error, USD per night", "$%.2f" % best["mae"],
            "$%.2f for the neighbourhood median" % baseline["mae"] if baseline is not None else "",
            source, "June 2026 prices predict September 2026 prices, %d listings, %s model.%s" % (
                n, model, last_price_note(table))),
        row("Pricing", "Median absolute error, % of price", "%.1f%%" % best["median_abs_pct_error"],
            "%.1f%% for the neighbourhood median" % baseline["median_abs_pct_error"] if baseline is not None else "",
            source),
        row("Pricing", "Share of real prices inside the suggested range", "%.1f%%" % best["range_coverage_pct"],
            "aim is 80%, the range is the 10% to 90% error band", source),
    ]
    return rows


def review_rows():
    folder = ROOT / "evals" / "reviews" / "human_evaluation"
    source = "evals/reviews/human_evaluation/"
    if not (folder / "summary.json").exists() or not (folder / "per_category.csv").exists():
        return [row("Reviews", "Complaint labels against reviewed labels", NOT_YET, "", source)]
    summary = json.loads((folder / "summary.json").read_text())
    per_category = pd.read_csv(folder / "per_category.csv")
    caveat = "References are AI-assisted labels reviewed by a person, not independent ground truth"
    return [
        row("Reviews", "Complaint category F1, average over %d categories" % len(per_category),
            "%.3f" % per_category["f1"].mean(), "lowest category %.3f (%s)" % (
                per_category["f1"].min(), per_category.loc[per_category["f1"].idxmin(), "category"]),
            source, "%d reviews scored. %s" % (summary["n_complete"], caveat)),
        row("Reviews", "Sentiment accuracy", "%.1f%%" % (100 * summary["sentiment_accuracy"]), "",
            source, caveat),
        row("Reviews", "Reviews the model classified", "%.1f%%" % (100 * summary["classification_coverage"]),
            "%d abstained" % summary["model_abstentions"], source),
    ]


def checker_rows():
    source = "evals/results/checker_eval_summary.md"
    try:
        from evals.checker_eval import evaluate
    except ImportError:
        return [row("Checker", "Planted errors caught", NOT_YET, "", source)]
    _, summary = evaluate()
    return [
        row("Checker", "Planted errors caught", "%d of %d (%.0f%%)" % (
            summary["caught"], summary["planted"], 100 * summary["catch_rate"]), "", source,
            "10 error types, each planted twice in real pricing results"),
        row("Checker", "Clean results flagged by mistake", "%d of %d (%.0f%%)" % (
            summary["flagged_by_mistake"], summary["clean"], 100 * summary["false_flag_rate"]), "", source,
            "Pricing results only. The checker was fixed while looking at these 40 cases, so this is not a fresh test"),
    ] + ([row("Checker", "Held-out clean results flagged by mistake", "%d of %d (%.0f%%)" % (
            summary["heldout_flagged_by_mistake"], summary["heldout_clean"], 100 * summary["heldout_false_flag_rate"]),
            "", source, "Real market, investment and reviews results the checker was never tuned on")]
         if "heldout_clean" in summary else []) + ([row("Checker", "Held-out planted errors caught", "%d of %d (%.0f%%)" % (
            summary["heldout_caught"], summary["heldout_planted"], 100 * summary["heldout_catch_rate"]),
            "", source, "Errors planted in market and reviews results after the fixes, with no checker change. Small sample")]
         if "heldout_planted" in summary else [])


def placeholder_rows(name, agent):
    """Market and investment have no evaluation file yet. Say so instead of leaving them out."""
    return [row(name, "Evaluation", NOT_YET, "", "src/agents/%s.py" % agent,
                "Add its result here when the owner records one")]


def workflow_rows():
    """Run every demo listing through the whole graph and count what happened."""
    from src.common.data import load_tables
    from src.graph.build_graph import run_listing

    listing_ids = [int(i) for i in load_tables()["demo_listings"]["listing_id"]]
    statuses, crashed, placeholders = {}, 0, set()
    for listing_id in listing_ids:
        state = run_listing(listing_id)
        status = (state.get("checker") or {}).get("status", "none")
        statuses[status] = statuses.get(status, 0) + 1
        crashed += bool(state.get("errors"))
        for agent in ["market", "pricing", "reviews", "investment"]:
            if "placeholder" in ((state.get(agent) or {}).get("flags") or []):
                placeholders.add(agent)
    status_text = ", ".join("%s %d" % (status, count) for status, count in sorted(statuses.items()))
    note = "Agents still placeholders: %s" % ", ".join(sorted(placeholders)) if placeholders else "All four agents are real"
    return [
        row("Whole workflow", "Demo listings run without an error", "%d of %d" % (len(listing_ids) - crashed,
                                                                             len(listing_ids)),
            "", "src/graph/build_graph.py", "Sample data, no API key"),
        row("Whole workflow", "Checker status over the demo listings", status_text, "",
            "src/graph/build_graph.py", note),
    ]


# ----- the table -----------------------------------------------------------------------

def build():
    rows = (pricing_rows() + review_rows() + checker_rows() + placeholder_rows("Market", "market")
            + placeholder_rows("Investment", "investment") + workflow_rows())
    return pd.DataFrame(rows)


def write(table):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS_DIR / "evaluation_summary.csv", index=False)
    lines = ["# Airbnb360 evaluation summary", "",
             "Made by `uv run python -m evals.summary_table`. Do not edit by hand; rerun it after a merge.", "",
             "| " + " | ".join(table.columns) + " |", "|" + "---|" * len(table.columns)]
    for _, values in table.iterrows():
        lines.append("| " + " | ".join(str(value) for value in values) + " |")
    (RESULTS_DIR / "evaluation_summary.md").write_text("\n".join(lines) + "\n")


def main():
    table = build()
    write(table)
    print(table[["Module", "Measure", "Result"]].to_string(index=False))
    print("\nWritten to evals/results/evaluation_summary.md")


if __name__ == "__main__":
    main()
