"""Run one listing end to end and print one combined result.

Run from the top folder of the repository:

    uv run python -m src.graph.run 31630602                   # sample data, readable text
    uv run python -m src.graph.run 31630602 --json            # the whole final state as JSON
    uv run python -m src.graph.run 31630602 --data curated    # full data (run the data pipeline first)

The listing ID must be in the data. The 20 demo listing IDs are in data/sample/demo_listings.csv.
"""
import argparse
import json
import math
import os

from src.common.contracts import ADVISOR_AGENTS


def to_plain(value):
    """Turn a value from the state into something JSON can hold.

    Table rows carry numpy numbers and NaN (pandas' mark for "missing"). JSON knows neither.
    numpy numbers become normal Python numbers and NaN becomes null.
    """
    if isinstance(value, dict):
        return {key: to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(item) for item in value]
    if hasattr(value, "item"):  # numpy numbers have .item(), which returns the plain Python number
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def format_result(state):
    """Return the final state as readable text: each agent's advice, the checker status, and the plan."""
    lines = ["Airbnb360 run for listing %s (snapshot %s)" % (state["listing_id"], state["snapshot_id"])]

    listing = state.get("listing")
    if listing is not None:
        lines.append("Listing: %s | %s | %s" % (listing["name"], listing["neighbourhood"], listing["room_type"]))

    for name in ADVISOR_AGENTS:
        result = state.get(name)
        if result is None:
            continue  # the run stopped before this agent, or the agent failed (see the errors below)
        lines += ["", "--- %s (uncertainty: %s)" % (name, result["uncertainty"]), result["recommendation"]]
        for item in result["evidence"]:
            lines.append("  evidence: %s = %s %s (%s)" % (item["label"], item["value"], item["unit"], item["kind"]))
        if result["flags"]:
            lines.append("  flags: " + "; ".join(result["flags"]))

    check = state.get("checker")
    if check is not None:
        lines += ["", "--- checker: %s" % check["status"]]
        lines += ["  " + line for line in check["trace"]]
        if check["held_items"]:
            lines.append("  held: " + ", ".join(check["held_items"]))

    plan = state.get("strategy")
    lines += ["", "--- combined plan"]
    if plan is None:
        lines.append("No plan. The run stopped before the strategy agent.")
    else:
        for position, action in enumerate(plan["plan"], start=1):
            lines.append("%d. %s" % (position, action))
        lines.append("Conflict rule: %s" % (plan["conflict_rule"] or "none needed"))
        lines.append("Based on: %s" % ", ".join(plan["used_agents"]))

    lines += ["", "--- errors"]
    lines += state["errors"] or ["none"]
    lines += ["", "Advice only. Nothing is changed on any listing."]
    return "\n".join(lines)


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Run one listing through every Airbnb360 agent.")
    parser.add_argument("listing_id", type=int, help="a listing ID from the data, for example 31630602")
    parser.add_argument("--data", choices=["sample", "curated"], default="sample",
                        help="which tables to read (default: sample)")
    parser.add_argument("--json", action="store_true", help="print the whole final state as JSON")
    options = parser.parse_args(arguments)

    # Tell every module which tables to read. This must happen before the graph runs.
    os.environ["AIRBNB360_DATA"] = options.data

    from src.graph.build_graph import run_listing  # imported here, after the data source is set

    state = run_listing(options.listing_id)
    if options.json:
        print(json.dumps(to_plain(state), indent=2))
    else:
        print(format_result(state))


if __name__ == "__main__":
    main()
