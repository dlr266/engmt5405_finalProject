"""Count how often the price conflict rule fires on every listing in the data. Owner: David Reeves.

Run from the top folder of the repository:

    uv run python -m src.graph.conflict_count                   # sample data, about 20 seconds
    uv run python -m src.graph.conflict_count --data curated    # full data, about 10 minutes

This is a measurement. It is not a step of the workflow and changes nothing in it.

For each listing it runs the market agent and the pricing agent, then asks the strategy agent's own
price conflict check (rule 2 in src/graph/strategy.py) what it would do. The review agent, the
investment agent and the checker are left out, because the price check does not read their results.
So the count assumes the checker held neither the market result nor the pricing result.

The result for the full data is saved as docs/strategy_conflict_count.md.
The sample data only prints its result, so the saved file always describes the full data.
"""
import argparse
import os

from src.common.config import REPO_ROOT, load_settings
from src.common.state import new_state

REPORT_FILE = REPO_ROOT / "docs" / "strategy_conflict_count.md"

# The three things that can happen to one listing.
CHECKED_AGREE = "checked, no conflict"
CHECKED_CONFLICT = "checked, conflict"
NOT_CHECKED = "not checked"


def check_one_listing(listing):
    """Run the price check for one listing row. Return a small dictionary that says what happened."""
    # Imported here, not at the top, so main() can choose the data source first (same as src/graph/run.py).
    from src.agents import market, pricing
    from src.graph import strategy

    state = new_state(listing["id"])
    state["listing"] = listing          # the workflow's first step does this. Here the row is already in hand

    results = {}                        # {agent name: result}, the shape the price check expects
    for name, module in [("market", market), ("pricing", pricing)]:
        try:
            results[name] = module.run(state)
            state[name] = results[name]     # the pricing agent may read the market result, as in the workflow
        except Exception:
            pass                            # a crashed agent has no result. The check below then says "Not checked"

    set_aside, rule = strategy.check_price_conflict(state, results, load_settings()["strategy"])

    if rule.startswith("Not checked:"):
        return {"listing_id": listing["id"], "outcome": NOT_CHECKED, "detail": rule}
    if set_aside is None:
        return {"listing_id": listing["id"], "outcome": CHECKED_AGREE, "detail": ""}
    return {"listing_id": listing["id"], "outcome": CHECKED_CONFLICT, "detail": rule}


def count_outcomes(outcomes):
    """Add up a list of outcomes. Return the totals and the reasons a check was not made."""
    totals = {"listings": len(outcomes), "checked": 0, "conflicts": 0, "not_checked": {}}
    for outcome in outcomes:
        if outcome["outcome"] == NOT_CHECKED:
            reason = outcome["detail"]
            totals["not_checked"][reason] = totals["not_checked"].get(reason, 0) + 1
        else:
            totals["checked"] += 1                      # the check was made, with or without a conflict
            if outcome["outcome"] == CHECKED_CONFLICT:
                totals["conflicts"] += 1
    return totals


def format_report(outcomes, source, snapshot_id):
    """Return the result as Markdown text: the totals, then one row for each conflict."""
    totals = count_outcomes(outcomes)
    share = 100 * totals["conflicts"] / totals["checked"] if totals["checked"] else 0.0

    lines = [
        "# How often the price conflict rule fires",
        "",
        "Written by `uv run python -m src.graph.conflict_count --data curated`. Do not edit by hand.",
        "",
        "Data: `%s`, snapshot %s. The rule is rule 2 in [`strategy_rules.md`](strategy_rules.md)." % (source, snapshot_id),
        "",
        "For each listing the market agent and the pricing agent were run, and the strategy agent's own price",
        "check was asked what it would do. The checker was not run, so the count assumes it held neither result.",
        "",
        "| What happened | Listings |",
        "|---|---|",
        "| All listings in the data | {:,} |".format(totals["listings"]),
        "| Price check made | {:,} |".format(totals["checked"]),
        "| Conflict: one agent points higher and the other lower | {:,} ({:.1f}% of the checks made) |".format(
            totals["conflicts"], share),
    ]
    # The reasons a check was not made, most common first. The name breaks a tie, so a rerun gives the same order.
    for reason, count in sorted(totals["not_checked"].items(), key=lambda pair: (-pair[1], pair[0])):
        lines.append("| {} | {:,} |".format(reason, count))

    lines += ["", "## The conflicts", ""]
    conflicts = [outcome for outcome in outcomes if outcome["outcome"] == CHECKED_CONFLICT]
    if not conflicts:
        lines.append("None.")
    else:
        lines += ["| Listing ID | What the strategy agent wrote |", "|---|---|"]
        for outcome in sorted(conflicts, key=lambda item: item["listing_id"]):
            lines.append("| %s | %s |" % (outcome["listing_id"], outcome["detail"]))

    lines += [
        "",
        "Limits: the pricing range comes from a fitted model, so a listing whose price sits right at the edge",
        "of its range can change sides on another computer. The count describes one snapshot.",
    ]
    return "\n".join(lines) + "\n"


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Count how often the price conflict rule fires.")
    parser.add_argument("--data", choices=["sample", "curated"], default="sample",
                        help="which tables to read (default: sample)")
    options = parser.parse_args(arguments)

    # Tell every module which tables to read. This must happen before an agent runs.
    os.environ["AIRBNB360_DATA"] = options.data
    from src.common.data import get_listing, load_tables

    tables = load_tables()
    listing_ids = list(tables["listings"]["id"])
    outcomes = []
    for position, listing_id in enumerate(listing_ids, start=1):
        outcomes.append(check_one_listing(get_listing(tables, listing_id)))   # the same row the workflow would load
        if position % 500 == 0:
            print("%d of %d listings done" % (position, len(listing_ids)))    # a full-data run is slow, so show progress

    report = format_report(outcomes, options.data, load_settings()["data"]["snapshot_id"])
    if options.data == "curated":
        REPORT_FILE.write_text(report, encoding="utf-8")
        print("wrote %s" % REPORT_FILE.relative_to(REPO_ROOT))
    print(report)


if __name__ == "__main__":
    main()
