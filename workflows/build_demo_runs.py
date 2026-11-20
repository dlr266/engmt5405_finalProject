"""Save current graph outputs for all 20 Chicago MVP listings.

Run from root: uv run python -m workflows.build_demo_runs
Run *after* teammates have merged agents. No API key is needed in offline mode.
Without financing inputs, the investment panel will correctly show missing-input flags.
"""
from src.common.data import default_source, load_tables
from src.graph.build_graph import run_listing
from workflows.demo_run_store import save_demo_run


def main():
    demo = load_tables()["demo_listings"]
    for listing_id in demo["listing_id"]:
        state = run_listing(int(listing_id))
        path = save_demo_run(state, source=default_source())
        print("Saved", path, "checker:", (state.get("checker") or {}).get("status"))


if __name__ == "__main__":
    main()
