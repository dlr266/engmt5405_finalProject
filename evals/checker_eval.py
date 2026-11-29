"""Checker test set (task 3.5, issue #19). Owner: Ziling Yan.

Builds 20 clean agent results and 20 with one planted error, runs the checker on each,
and records two rates:

- catch rate: share of planted errors the checker catches
- false flag rate: share of clean results the checker flags by mistake

The clean results are the real pricing agent's output for the 20 demo listings.
Each planted case takes one of those results and breaks exactly one thing.

Limit: the checker was fixed while looking at these 40 cases (see docs/eval_changelog.md), so their rates
are not a fresh test. A third set is: the real market, investment and reviews results for the same
20 demo listings (60 clean results; reviews from Xinrui's saved live run). The checker was never tuned on them. Their false flag rate is reported
separately as the held-out false flag rate.

What counts:
- A planted error is caught when the checker says FAIL, or writes its own FLAG line that names the broken claim
  or agent. A FLAG that only repeats the agent's own flags or high uncertainty does not count as a catch.
- A clean result is flagged by mistake when the checker says FAIL, or writes its own FLAG line.
  Passing on the agent's own flags or high uncertainty is the checker doing its job, not a mistake.

Run it (no API key needed, uses the sample data):
    uv run python -m evals.checker_eval
It prints the two rates and writes evals/results/checker_eval_cases.csv and evals/results/checker_eval_summary.md.
"""
import copy
import json
from pathlib import Path

import pandas as pd

from src.agents import checker, investment, market, pricing, reviews
from src.common.contracts import ADVISOR_AGENTS, make_result
from src.common.data import get_listing, load_tables
from src.common.state import new_state

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "evals" / "results"
PASS_THROUGH = ("agent raised flags", "uncertainty is high")   # the agent's own warnings, passed on by the checker
FAKE_LISTING_ID = 999999999


# ----- building the cases --------------------------------------------------------------

def demo_listing_ids():
    return pd.read_csv(ROOT / "data" / "sample" / "demo_listings.csv")["listing_id"].astype(int).tolist()


def clean_pricing_result(listing_id):
    """The real pricing agent's result for one demo listing."""
    state = new_state(listing_id)
    state["listing"] = get_listing(load_tables(), listing_id)
    return pricing.run(state)


def find(result, claim_id):
    for item in result["evidence"]:
        if item["claim_id"] == claim_id:
            return item
    return None


def observed_item(result):
    """The neighbourhood median if there is one, else the current price, else None."""
    return find(result, "pricing.neighbourhood_median") or find(result, "pricing.current_price")


def other_listing_id(listing_id):
    """A real listing ID with a price, different from this one."""
    listings = load_tables()["listings"].dropna(subset=["price_per_night"])
    return int(listings.loc[listings["id"] != listing_id, "id"].iloc[0])


# Each planted error takes a clean result, breaks one thing, and returns (result, claim or agent it broke, description).
# It returns None when the result has nothing of that kind to break, so another listing is tried.

def wrong_number_10_percent(result, listing_id):
    item = observed_item(result)
    if item is None:
        return None
    item["value"] = round(item["value"] * 1.10)
    return result, item["claim_id"], "observed number raised by 10%"


def decimal_slip(result, listing_id):
    item = observed_item(result)
    if item is None:
        return None
    item["value"] = item["value"] * 10
    return result, item["claim_id"], "observed number multiplied by 10"


def fake_listing_id(result, listing_id):
    item = observed_item(result)
    if item is None:
        return None
    item["source"]["listing_ids"] = item["source"]["listing_ids"] + [FAKE_LISTING_ID]
    return result, item["claim_id"], "listing ID that does not exist added to the source"


def wrong_listing(result, listing_id):
    item = find(result, "pricing.current_price")
    if item is None:
        return None
    item["source"]["listing_ids"] = [other_listing_id(listing_id)]
    return result, item["claim_id"], "current price says it comes from a different listing"


def wrong_column(result, listing_id):
    item = observed_item(result)
    if item is None:
        return None
    item["source"]["column"] = "price"
    return result, item["claim_id"], "source column that does not exist"


def wrong_calculation(result, listing_id):
    item = find(result, "pricing.neighbourhood_median")
    if item is None:
        return None
    item["source"]["calculation"] = "max"
    return result, item["claim_id"], "median labelled as a max"


def invented_number_in_text(result, listing_id):
    result["recommendation"] += " Hosts like you usually earn $4,321 a month."
    return result, "pricing", "number in the advice with no evidence item"


def changed_number_in_text(result, listing_id):
    estimate = find(result, "pricing.estimate")
    if estimate is None or "$%d" % estimate["value"] not in result["recommendation"]:
        return None
    wrong = estimate["value"] + 37
    result["recommendation"] = result["recommendation"].replace("$%d" % estimate["value"], "$%d" % wrong, 1)
    return result, "pricing", "number in the advice changed so it no longer matches its evidence"


def modeled_value_as_text(result, listing_id):
    item = find(result, "pricing.estimate")
    if item is None:
        return None
    item["value"] = "about %d" % item["value"]
    return result, item["claim_id"], "modeled value written as text"


def missing_result(result, listing_id):
    return None, "pricing", "agent result missing, as if the agent crashed"


PLANTED_ERRORS = [wrong_number_10_percent, decimal_slip, fake_listing_id, wrong_listing, wrong_column,
                  wrong_calculation, invented_number_in_text, changed_number_in_text, modeled_value_as_text,
                  missing_result]


def build_cases():
    """20 clean cases and 20 planted cases, as a list of dicts."""
    listing_ids = demo_listing_ids()
    clean = {listing_id: clean_pricing_result(listing_id) for listing_id in listing_ids}

    cases = [{"case": "clean_%02d" % (i + 1), "kind": "clean", "listing_id": listing_id, "planted": "",
              "target": "", "result": clean[listing_id]} for i, listing_id in enumerate(listing_ids)]

    # Each error type twice, on listings taken in turn, skipping a listing that has nothing of that kind to break.
    position = 0
    for round_number in range(2):
        for plant in PLANTED_ERRORS:
            for tries in range(len(listing_ids)):
                listing_id = listing_ids[(position + tries) % len(listing_ids)]
                planted = plant(copy.deepcopy(clean[listing_id]), listing_id)
                if planted is not None:
                    break
            position = (position + tries + 1) % len(listing_ids)
            result, target, description = planted
            cases.append({"case": "planted_%02d" % (len(cases) - len(listing_ids) + 1), "kind": "planted",
                          "listing_id": listing_id, "planted": description, "target": target, "result": result})
    return cases


HELD_OUT_AGENTS = {"market": market, "investment": investment, "reviews": reviews}
# Xinrui's saved live run of the review agent. Offline, the review agent has no model labels, so its results
# cite no complaints or quotes. The live run has both, which is what the checker needs to be tested on.
SAVED_REVIEW_RUNS = ROOT / "evals" / "reviews" / "live_run" / "demo_runs.json"


def agent_result(name, listing_id):
    if name == "reviews" and SAVED_REVIEW_RUNS.exists():
        runs = {int(run["listing_id"]): run["result"] for run in json.loads(SAVED_REVIEW_RUNS.read_text())}
        if listing_id in runs:
            return runs[listing_id]
    state = new_state(listing_id)
    state["listing"] = get_listing(load_tables(), listing_id)
    return HELD_OUT_AGENTS[name].run(state)


def held_out_cases():
    """Real market, investment and reviews results for the demo listings. Never used to tune the checker."""
    cases = []
    for name in HELD_OUT_AGENTS:
        for listing_id in demo_listing_ids():
            cases.append({"case": "heldout_%s_%d" % (name, listing_id), "kind": "heldout_clean", "agent": name,
                          "listing_id": listing_id, "planted": "", "target": "", "result": agent_result(name, listing_id)})
    return cases


# Planted errors in market and reviews results. Written after the checker fixes, and the checker was not changed
# to catch them, so they give the catch rate a fresh test.

def first_with(result, test):
    return next((item for item in result["evidence"] if test(item)), None)


def market_median_raised(result, listing_id):
    item = first_with(result, lambda e: e["kind"] == "observed" and e["source"]["calculation"] == "median")
    if item is None:
        return None
    item["value"] = round(item["value"] * 1.15, 2)
    return result, item["claim_id"], "market median raised by 15%"


def market_fake_comparable(result, listing_id):
    item = first_with(result, lambda e: e["kind"] == "observed" and e["source"]["calculation"] == "median")
    if item is None:
        return None
    item["source"]["listing_ids"] = item["source"]["listing_ids"] + [FAKE_LISTING_ID]
    return result, item["claim_id"], "market median cites a listing that does not exist"


def market_wrong_count(result, listing_id):
    item = first_with(result, lambda e: e["kind"] == "observed" and e["source"]["calculation"] == "count")
    if item is None:
        return None
    item["value"] = item["value"] + 3
    return result, item["claim_id"], "market count raised by 3"


def review_fake_id(result, listing_id):
    item = first_with(result, lambda e: e["source"].get("review_ids"))
    if item is None:
        return None
    item["source"]["review_ids"] = item["source"]["review_ids"] + ["1"]
    if "count" in item["source"]["calculation"].lower():
        item["value"] = len(set(item["source"]["review_ids"]))
    return result, item["claim_id"], "review count cites a review ID that does not exist"


def review_invented_quote(result, listing_id):
    item = first_with(result, lambda e: e["source"].get("review_quotes"))
    if item is None:
        return None
    item["source"]["review_quotes"][0]["quote"] = "The heating was broken the whole stay"
    return result, item["claim_id"], "review quote that is not in the review"


def review_count_off(result, listing_id):
    item = first_with(result, lambda e: e["source"].get("review_ids")
                      and "count of distinct" in e["source"]["calculation"].lower())
    if item is None:
        return None
    item["value"] = item["value"] + 1
    return result, item["claim_id"], "review count one higher than the reviews it cites"


HELD_OUT_ERRORS = {"market": [market_median_raised, market_fake_comparable, market_wrong_count],
                   "reviews": [review_fake_id, review_invented_quote, review_count_off]}


def held_out_planted_cases(clean_cases):
    """Each held-out error type planted once, in the first listing whose result has something of that kind."""
    cases = []
    for agent, plants in HELD_OUT_ERRORS.items():
        results = [case for case in clean_cases if case["agent"] == agent]
        for plant in plants:
            for case in results:
                planted = plant(copy.deepcopy(case["result"]), case["listing_id"])
                if planted is not None:
                    result, target, description = planted
                    cases.append({"case": "heldout_planted_%s" % plant.__name__, "kind": "heldout_planted",
                                  "agent": agent, "listing_id": case["listing_id"], "planted": description,
                                  "target": target, "result": result})
                    break
    return cases


# ----- running the checker -------------------------------------------------------------

def run_checker(listing_id, agent_result, checker_module=checker, agent="pricing"):
    """Run the checker on a state where one agent holds the result and the others return clean, empty results."""
    state = new_state(listing_id)
    for name in ADVISOR_AGENTS:
        state[name] = make_result(name, "No advice in this test.", [], [], "low", [])
    state[agent] = agent_result
    return checker_module.run(state)


def checker_lines(check):
    """FAIL and FLAG lines the checker wrote itself, not the agent's own warnings passed on."""
    return [line for line in check["trace"]
            if line.startswith(("FAIL", "FLAG")) and not any(text in line for text in PASS_THROUGH)]


def judge(case, check):
    own = checker_lines(check)
    if case["kind"] in ("clean", "heldout_clean"):
        return check["status"] == "FAIL" or bool(own)
    # Lines look like "FLAG pricing: ..." or "FAIL pricing.current_price: ...", so match the name followed by ":".
    target = case["target"] + ":"
    return check["status"] == "FAIL" or any(target in line for line in own)


def evaluate(checker_module=checker, include_held_out=True):
    """Run every case and return (table of cases, summary numbers)."""
    rows = []
    cases = build_cases()
    if include_held_out:
        held_out = held_out_cases()
        cases += held_out + held_out_planted_cases(held_out)
    for case in cases:
        check = run_checker(case["listing_id"], case["result"], checker_module, case.get("agent", "pricing"))
        own = checker_lines(check)
        rows.append({"case": case["case"], "kind": case["kind"], "listing_id": case["listing_id"],
                     "planted_error": case["planted"], "checker_status": check["status"],
                     "flagged": judge(case, check), "checker_lines": " | ".join(own)})
    table = pd.DataFrame(rows)
    planted = table[table["kind"] == "planted"]
    clean = table[table["kind"] == "clean"]
    summary = {
        "planted": len(planted), "caught": int(planted["flagged"].sum()),
        "clean": len(clean), "flagged_by_mistake": int(clean["flagged"].sum()),
    }
    summary["catch_rate"] = summary["caught"] / summary["planted"]
    summary["false_flag_rate"] = summary["flagged_by_mistake"] / summary["clean"]
    held_out = table[table["kind"] == "heldout_clean"]
    if len(held_out):
        summary["heldout_clean"] = len(held_out)
        summary["heldout_flagged_by_mistake"] = int(held_out["flagged"].sum())
        summary["heldout_false_flag_rate"] = summary["heldout_flagged_by_mistake"] / summary["heldout_clean"]
    held_out_planted = table[table["kind"] == "heldout_planted"]
    if len(held_out_planted):
        summary["heldout_planted"] = len(held_out_planted)
        summary["heldout_caught"] = int(held_out_planted["flagged"].sum())
        summary["heldout_catch_rate"] = summary["heldout_caught"] / summary["heldout_planted"]
    return table, summary


def write_results(table, summary):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS_DIR / "checker_eval_cases.csv", index=False)
    planted = table[table["kind"].isin(["planted", "heldout_planted"])]
    missed = planted[~planted["flagged"]]
    lines = [
        "# Checker test set results (issue #19)",
        "",
        "Made by `uv run python -m evals.checker_eval` on the sample data. Every case is in `checker_eval_cases.csv`.",
        "",
        "| Measure | Result |",
        "|---|---|",
        "| Catch rate | %d of %d planted errors caught (%.0f%%) |" % (summary["caught"], summary["planted"],
                                                                    summary["catch_rate"] * 100),
        "| False flag rate | %d of %d clean results flagged by mistake (%.0f%%) |" % (
            summary["flagged_by_mistake"], summary["clean"], summary["false_flag_rate"] * 100),
        "| Held-out false flag rate | %s |" % (
            "%d of %d clean results flagged by mistake (%.0f%%)" % (summary["heldout_flagged_by_mistake"],
                                                                    summary["heldout_clean"],
                                                                    summary["heldout_false_flag_rate"] * 100)
            if "heldout_clean" in summary else "not measured"),
        "| Held-out catch rate | %s |" % (
            "%d of %d planted errors caught (%.0f%%)" % (summary["heldout_caught"], summary["heldout_planted"],
                                                         summary["heldout_catch_rate"] * 100)
            if "heldout_planted" in summary else "not measured"),
        "",
        "Clean results are the real pricing agent's output for the 20 demo listings. Each planted case breaks one thing",
        "in one of those results. A FLAG that only passes on the agent's own flags or high uncertainty is not counted",
        "as a catch or as a mistake.",
        "",
        "**Limit.** The checker was fixed while looking at the first 40 cases (see `docs/eval_changelog.md`), so the",
        "catch rate and false flag rate are not a fresh test, and their clean cases are pricing results only. The",
        "held-out row is the fresh test: the real market, investment and reviews results for the same 20 demo listings,",
        "which the checker was never tuned on, plus 6 errors planted in them after the fixes, with no checker change.",
        "Six held-out errors is a small sample, so read that rate as a check, not a precise number.",
        "",
        "## Planted errors",
        "",
        "| Case | Error | Checker status | Caught |",
        "|---|---|---|---|",
    ]
    for _, row in planted.iterrows():
        lines.append("| %s | %s | %s | %s |" % (row["case"], row["planted_error"], row["checker_status"],
                                                "yes" if row["flagged"] else "no"))
    lines += ["", "## Missed errors", ""]
    lines += ["- %s: %s" % (row["case"], row["planted_error"]) for _, row in missed.iterrows()] or ["None."]
    (RESULTS_DIR / "checker_eval_summary.md").write_text("\n".join(lines) + "\n")


def main():
    table, summary = evaluate()
    write_results(table, summary)
    print("Catch rate: %d of %d (%.0f%%)" % (summary["caught"], summary["planted"], summary["catch_rate"] * 100))
    print("False flag rate: %d of %d (%.0f%%)" % (summary["flagged_by_mistake"], summary["clean"],
                                                  summary["false_flag_rate"] * 100))
    if "heldout_planted" in summary:
        print("Held-out catch rate: %d of %d (%.0f%%)" % (summary["heldout_caught"], summary["heldout_planted"],
                                                      summary["heldout_catch_rate"] * 100))
    if "heldout_clean" in summary:
        print("Held-out false flag rate: %d of %d (%.0f%%)" % (summary["heldout_flagged_by_mistake"],
                                                           summary["heldout_clean"],
                                                           summary["heldout_false_flag_rate"] * 100))
    print("Written to evals/results/")


if __name__ == "__main__":
    main()
