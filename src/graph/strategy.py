"""Strategy agent. Owner: David Reeves.

It turns the agent results into one combined plan. It makes no LLM call and computes no new number.
It only picks, drops, and orders the advice the other agents wrote.

The written rules, in the order they are applied:

1. Checker rule. A result the checker held is not used.
2. Price conflict rule. The market agent and the pricing agent can point in opposite directions:
   one number says the price should go up, the other says it should go down. Then only one agent is
   followed: the one with the lower uncertainty. On a tie, the agent named in the settings file
   (market, because its number is observed and the pricing number is modeled). The other agent's
   advice is set aside, and the rule is written into the result so the host can see it.
3. Order rule. The advice that is left is listed in the order set in the settings file.

The settings are in the [strategy] section of config/decisions.toml.
"""
import math
import numbers

from src.common.config import load_settings
from src.common.contracts import ADVISOR_AGENTS

# A lower rank means the agent is more sure of its advice.
UNCERTAINTY_RANK = {"low": 0, "medium": 1, "high": 2}


def is_number(value):
    """True for a real number. False for text, None, True/False, and NaN (pandas' mark for "missing")."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return False
    return not math.isnan(value)


def usable_results(state):
    """Rule 1. Return {agent name: result} for every agent result the checker did not hold."""
    check = state.get("checker") or {}  # no checker result means nothing was held
    # The checker lists what it held: an agent's name, or the claim ID of one number.
    held = set(check.get("held_items", [])) | set(check.get("invalid_sources", []))

    results = {}
    for name in ADVISOR_AGENTS:
        result = state.get(name)
        if result is None or name in held:
            continue  # the agent did not run, or the checker held its whole result
        claim_ids = {item["claim_id"] for item in result["evidence"]}
        if claim_ids & held:  # "&" keeps the claim IDs that are in both sets
            continue  # one wrong number is enough to leave the whole result out
        results[name] = result
    return results


def find_evidence(result, claim_id):
    """Return the evidence item with this claim ID, or None if the result has no such item."""
    for item in result["evidence"]:
        if item["claim_id"] == claim_id:
            return item
    return None


def price_direction(suggested_price, current_price, tolerance):
    """Say where a suggested price sits against the listing's own price: "higher", "lower", or "same"."""
    if suggested_price > current_price * (1 + tolerance):
        return "higher"
    if suggested_price < current_price * (1 - tolerance):
        return "lower"
    return "same"  # inside the tolerance band, for example within 5%


def check_price_conflict(state, results, settings):
    """Rule 2. Return (the agent to set aside, the text for conflict_rule).

    The agent is None when nothing is set aside. The text is empty when the two agents agree.
    When the check cannot be made, nothing is set aside and the text starts with "Not checked:".
    """
    listing = state.get("listing") or {}
    current_price = listing.get("price_per_night")
    if not is_number(current_price) or current_price <= 0:
        return None, "Not checked: this listing has no price to compare with."
    if listing.get("stay_type") != "short":
        # A long-stay quote is a different kind of price. Different kinds are never compared (contract, section 7).
        return None, "Not checked: this listing's price is not a short-stay quote."

    directions = {}
    for name in ["market", "pricing"]:
        if name not in results:
            return None, "Not checked: there is no usable %s result." % name
        claim_id = settings[name + "_price_claim"]  # for example "market.median_price"
        item = find_evidence(results[name], claim_id)
        if item is None or not is_number(item["value"]):
            return None, "Not checked: the %s result has no number with the claim ID '%s'." % (name, claim_id)
        if item["source"]["snapshot_id"] != state["snapshot_id"]:
            # A number from another snapshot may use another price definition. Never mix them.
            return None, "Not checked: '%s' comes from a different snapshot than this run." % claim_id
        directions[name] = price_direction(item["value"], current_price, settings["same_price_tolerance"])

    # A conflict means exactly this: one agent points higher and the other points lower.
    if set(directions.values()) != {"higher", "lower"}:
        return None, ""

    market_rank = UNCERTAINTY_RANK[results["market"]["uncertainty"]]
    pricing_rank = UNCERTAINTY_RANK[results["pricing"]["uncertainty"]]
    if market_rank < pricing_rank:
        followed = "market"
    elif pricing_rank < market_rank:
        followed = "pricing"
    else:
        followed = settings["tie_winner"]  # equal uncertainty: the settings file decides
    set_aside = "pricing" if followed == "market" else "market"

    rule = ("The market evidence points to a %s price and the pricing evidence points to a %s price. "
            "Rule: follow the agent with the lower uncertainty. On a tie, follow %s. "
            "Followed: %s (%s uncertainty). Set aside: %s (%s uncertainty)." % (
                directions["market"], directions["pricing"], settings["tie_winner"],
                followed, results[followed]["uncertainty"], set_aside, results[set_aside]["uncertainty"]))
    return set_aside, rule


def run(state):
    """Take the shared state and return one combined plan (contract, section 6)."""
    settings = load_settings()["strategy"]
    results = usable_results(state)                                              # rule 1
    set_aside, conflict_rule = check_price_conflict(state, results, settings)   # rule 2

    # Rule 3. Start from the order in the settings file. An agent missing from that list goes last, never dropped.
    order = [name for name in settings["agent_priority"] if name in ADVISOR_AGENTS]
    order += [name for name in ADVISOR_AGENTS if name not in order]

    plan = []
    used_agents = []
    for name in order:
        if name in results and name != set_aside:
            plan.append(results[name]["recommendation"])
            used_agents.append(name)
    return {"plan": plan, "conflict_rule": conflict_rule, "used_agents": used_agents}
