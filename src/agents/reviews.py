"""Guest Review Intelligence agent. Owner: Xinrui Xu.

This is a placeholder. It returns a valid but empty result so the workflow can run end to end.
The owner replaces the body of run() with the real agent, which finds recurring complaints in guest reviews and suggests fixes.
Keep the function name and the shape of the result (see docs/contracts.md).
"""
from src.common.contracts import make_result


def run(state):
    """Take the shared state and return one agent result."""
    return make_result(
        agent="reviews",
        recommendation="Placeholder: the reviews agent is not built yet.",
        evidence=[],
        assumptions=["This is placeholder output, not real advice."],
        uncertainty="high",
        flags=["placeholder"],
    )
