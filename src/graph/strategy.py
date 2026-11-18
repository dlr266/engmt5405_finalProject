"""Strategy agent. Owner: David Reeves.

This is a placeholder. It lists each agent's recommendation in a fixed order.
The real version turns conflicting advice into one plan and states the rule it used.
"""
from src.common.contracts import ADVISOR_AGENTS


def run(state):
    """Take the shared state and return one combined plan."""
    plan = []
    used_agents = []
    for name in ADVISOR_AGENTS:
        result = state.get(name)
        if result is not None:
            plan.append(result["recommendation"])
            used_agents.append(name)
    return {"plan": plan, "conflict_rule": "", "used_agents": used_agents}
