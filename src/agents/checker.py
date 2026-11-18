"""Checker agent. Owner: Ziling Yan.

This is a placeholder. It only checks that each agent result follows the contract.
The owner replaces the body of run() with the real checker, which also recomputes every number
from the data and confirms that every listing ID exists.
Keep the function name and the shape of the result (see docs/contracts.md).
"""
from src.common.contracts import ADVISOR_AGENTS, find_result_problems, make_checker_result


def run(state):
    """Take the shared state and return one checker result."""
    trace = []
    held_items = []
    has_flags = False

    for name in ADVISOR_AGENTS:
        result = state.get(name)
        if result is None:
            trace.append("%s: no result" % name)
            held_items.append(name)
            continue

        problems = find_result_problems(result)
        if problems:
            trace.append("%s: contract problems: %s" % (name, "; ".join(problems)))
            held_items.append(name)
        else:
            trace.append("%s: follows the contract" % name)
            if result["flags"]:
                has_flags = True

    if held_items:
        status = "FAIL"
    elif has_flags:
        status = "FLAG"
    else:
        status = "PASS"
    return make_checker_result(status=status, invalid_sources=[], held_items=held_items, trace=trace)
