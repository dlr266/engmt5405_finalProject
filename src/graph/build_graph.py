"""The LangGraph workflow: one listing goes through every agent in a fixed order.

    load listing -> market -> pricing -> reviews -> investment -> checker -> strategy

- Each box is a "node": a small function that reads the shared state and returns the keys it fills in.
- LangGraph runs the nodes in the order of the arrows ("edges") and merges what each node returns
  into the state.
- Two arrows have a condition. If the listing is not in the data, the run stops after the first node.
  If the checker says FAIL, the run stops before the strategy agent.

Use it like this:

    from src.graph.build_graph import run_listing
    final_state = run_listing(31630602)

To see the diagram of the graph:  uv run python -m src.graph.build_graph
"""
from langgraph.graph import END, START, StateGraph

from src.agents import checker, investment, market, pricing, reviews
from src.common.data import default_source, get_listing, load_tables
from src.common.state import State, new_state
from src.graph import strategy


def load_listing(state):
    """First node. Look up the listing in the data and put its row into the state."""
    listing = get_listing(load_tables(), state["listing_id"])
    if listing is None:
        message = "Listing %s is not in the %s data (snapshot %s)." % (
            state["listing_id"], default_source(), state["snapshot_id"])
        return {"errors": state["errors"] + [message]}
    if listing["snapshot_id"] != state["snapshot_id"]:
        message = "The data is snapshot %s, but the run asked for %s." % (listing["snapshot_id"], state["snapshot_id"])
        return {"errors": state["errors"] + [message]}
    return {"listing": listing}


def run_agent(state, key, module):
    """Run one advisor agent and return its result under the agent's key.

    If the agent crashes, the run goes on. The error is recorded, the agent's key stays empty,
    and the checker then reports that the result is missing.
    """
    try:
        return {key: module.run(state)}
    except Exception as error:
        message = "%s agent failed: %s: %s" % (key, type(error).__name__, error)
        return {"errors": state["errors"] + [message]}


# One node for each advisor agent. Each is a single line, so the order below is easy to read.
def market_node(state):
    return run_agent(state, "market", market)


def pricing_node(state):
    return run_agent(state, "pricing", pricing)


def reviews_node(state):
    return run_agent(state, "reviews", reviews)


def investment_node(state):
    return run_agent(state, "investment", investment)


def checker_node(state):
    """Run the checker on the four agent results."""
    return {"checker": checker.run(state)}


def strategy_node(state):
    """Combine the agent results into one plan."""
    return {"strategy": strategy.run(state)}


def after_load(state):
    """Decide where to go after the first node: on to the agents, or stop."""
    return "continue" if state.get("listing") is not None else "stop"


def after_checker(state):
    """Decide where to go after the checker. A FAIL stops the run, so a wrong number never reaches the plan."""
    return "stop" if state["checker"]["status"] == "FAIL" else "continue"


def build_graph():
    """Connect the nodes and return the workflow, ready to run."""
    graph = StateGraph(State)

    # The nodes. A node name must differ from every state key, so each one ends in "_agent".
    graph.add_node("load_listing", load_listing)
    graph.add_node("market_agent", market_node)
    graph.add_node("pricing_agent", pricing_node)
    graph.add_node("reviews_agent", reviews_node)
    graph.add_node("investment_agent", investment_node)
    graph.add_node("checker_agent", checker_node)
    graph.add_node("strategy_agent", strategy_node)

    # The arrows, in order.
    graph.add_edge(START, "load_listing")
    graph.add_conditional_edges("load_listing", after_load, {"continue": "market_agent", "stop": END})
    graph.add_edge("market_agent", "pricing_agent")       # pricing can read the market result
    graph.add_edge("pricing_agent", "reviews_agent")
    graph.add_edge("reviews_agent", "investment_agent")
    graph.add_edge("investment_agent", "checker_agent")
    graph.add_conditional_edges("checker_agent", after_checker, {"continue": "strategy_agent", "stop": END})
    graph.add_edge("strategy_agent", END)
    return graph.compile()


def run_listing(listing_id, investment_inputs=None):
    """Run one listing through the whole workflow and return the final state."""
    state = new_state(listing_id, investment_inputs=investment_inputs)
    return build_graph().invoke(state)


if __name__ == "__main__":
    # Print the graph as a Mermaid diagram. Paste it into the README or a slide.
    print(build_graph().get_graph().draw_mermaid())
