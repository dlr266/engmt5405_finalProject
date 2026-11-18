"""The shared state: one plain dictionary that passes through the whole workflow.

Each step reads what it needs and fills in its own key. Nobody edits another module's key.
The table in docs/contracts.md lists every key and who writes it.
"""
from typing import TypedDict


class State(TypedDict, total=False):
    """The keys of the shared state. LangGraph needs this list to know what the workflow may write.

    It is still a plain dictionary when the code runs. The words after each colon only say what kind
    of value the key holds. Keep this list the same as the table in docs/contracts.md.
    """
    snapshot_id: str
    listing_id: int
    investment_inputs: dict
    listing: dict
    market: dict
    pricing: dict
    reviews: dict
    investment: dict
    checker: dict
    strategy: dict
    human_approved: bool
    errors: list


def new_state(listing_id, snapshot_id="2026-09-19", investment_inputs=None):
    """Start a run for one listing. Everything except the inputs begins empty."""
    return {
        # Inputs for the run.
        "snapshot_id": snapshot_id,
        "listing_id": listing_id,
        "investment_inputs": investment_inputs or {},  # property price and financing terms, typed by the user

        # Filled in by the data loader.
        "listing": None,

        # Filled in by the four advisor agents. Each holds one agent result.
        "market": None,
        "pricing": None,
        "reviews": None,
        "investment": None,

        # Filled in by the checker, the strategy agent, and the dashboard.
        "checker": None,
        "strategy": None,
        "human_approved": False,

        # Any step can add a message here instead of crashing.
        "errors": [],
    }
