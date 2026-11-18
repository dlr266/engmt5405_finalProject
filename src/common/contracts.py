"""The shared contract: what every agent returns, and how to check it.

Every agent is one function:  run(state) -> agent result (a plain dictionary).
Use the helper functions below to build results, so every module has the same shape.
The full explanation is in docs/contracts.md. If you change this file, tell the whole team first.
"""

# Allowed values for fixed-choice fields.
EVIDENCE_KINDS = ["observed", "modeled", "assumed"]
UNCERTAINTY_LEVELS = ["low", "medium", "high"]
CHECKER_STATUSES = ["PASS", "FLAG", "FAIL"]
ADVISOR_AGENTS = ["market", "pricing", "reviews", "investment"]


def make_source(snapshot_id, table, column, listing_ids, calculation):
    """Say where a number came from, so the checker can recompute it."""
    return {
        "snapshot_id": snapshot_id,        # for example "2026-09-19"
        "table": table,                    # for example "listings"
        "column": column,                  # for example "price_per_night"
        "listing_ids": list(listing_ids),  # the rows that were used
        "calculation": calculation,        # for example "median"
    }


def make_evidence(claim_id, label, value, unit, kind, source):
    """One number (or short fact) that supports a recommendation."""
    return {
        "claim_id": claim_id,  # short unique name, for example "market.median_price"
        "label": label,        # words a host can read
        "value": value,        # the number, computed in Python
        "unit": unit,          # for example "USD per night" or "listings"
        "kind": kind,          # "observed", "modeled", or "assumed"
        "source": source,      # built with make_source()
    }


def make_result(agent, recommendation, evidence, assumptions, uncertainty, flags):
    """The dictionary every advisor agent returns."""
    return {
        "agent": agent,                    # "market", "pricing", "reviews", or "investment"
        "recommendation": recommendation,  # plain-language advice
        "evidence": list(evidence),        # list of items built with make_evidence()
        "assumptions": list(assumptions),  # list of plain sentences
        "uncertainty": uncertainty,        # "low", "medium", or "high"
        "flags": list(flags),              # problems a person should look at
    }


def make_checker_result(status, invalid_sources, held_items, trace):
    """The dictionary the checker returns."""
    return {
        "status": status,                          # "PASS", "FLAG", or "FAIL"
        "invalid_sources": list(invalid_sources),  # claim IDs whose source could not be verified
        "held_items": list(held_items),            # claim IDs kept out of the final plan
        "trace": list(trace),                      # one line per check that was run
    }


def find_evidence_problems(item):
    """Return a list of problems with one evidence item. An empty list means it is valid."""
    problems = []
    for field in ["claim_id", "label", "value", "unit", "kind", "source"]:
        if field not in item:
            problems.append("evidence item is missing '%s'" % field)
    if problems:
        return problems

    name = item["claim_id"]
    if item["kind"] not in EVIDENCE_KINDS:
        problems.append("%s: kind must be one of %s" % (name, EVIDENCE_KINDS))
    source = item["source"]
    if not isinstance(source, dict):
        return problems + ["%s: source must be a dictionary" % name]
    for field in ["snapshot_id", "table", "column", "listing_ids", "calculation"]:
        if field not in source:
            problems.append("%s: source is missing '%s'" % (name, field))
    return problems


def find_result_problems(result):
    """Return a list of problems with one agent result. An empty list means it is valid."""
    if not isinstance(result, dict):
        return ["agent result must be a dictionary"]

    problems = []
    for field in ["agent", "recommendation", "evidence", "assumptions", "uncertainty", "flags"]:
        if field not in result:
            problems.append("agent result is missing '%s'" % field)
    if problems:
        return problems

    if result["agent"] not in ADVISOR_AGENTS:
        problems.append("agent must be one of %s" % ADVISOR_AGENTS)
    if not isinstance(result["recommendation"], str) or not result["recommendation"].strip():
        problems.append("recommendation must be a non-empty string")
    if result["uncertainty"] not in UNCERTAINTY_LEVELS:
        problems.append("uncertainty must be one of %s" % UNCERTAINTY_LEVELS)
    for field in ["evidence", "assumptions", "flags"]:
        if not isinstance(result[field], list):
            problems.append("'%s' must be a list" % field)
    if isinstance(result["evidence"], list):
        for item in result["evidence"]:
            problems += find_evidence_problems(item)
    return problems


def find_checker_problems(result):
    """Return a list of problems with a checker result. An empty list means it is valid."""
    if not isinstance(result, dict):
        return ["checker result must be a dictionary"]

    problems = []
    for field in ["status", "invalid_sources", "held_items", "trace"]:
        if field not in result:
            problems.append("checker result is missing '%s'" % field)
    if problems:
        return problems
    if result["status"] not in CHECKER_STATUSES:
        problems.append("status must be one of %s" % CHECKER_STATUSES)
    return problems
