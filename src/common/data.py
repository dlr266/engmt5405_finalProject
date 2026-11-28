"""Load the data tables.

    from src.common.data import load_tables
    tables = load_tables()            # the small sample that is committed to the repository
    listings = tables["listings"]     # one row per listing (the 20 demo listings and their neighbours)
    reviews = tables["reviews"]       # recent reviews for the 20 demo listings
    demo = tables["demo_listings"]    # the 20 demo listing IDs and why each one was chosen

The sample is enough to build and test. For the full tables, run the data pipeline once:

    uv run python -m src.data_pipeline.build

Then use load_tables("curated"). The same three tables come back, with every Chicago listing.
To make every module read the full tables in one run, set the environment variable AIRBNB360_DATA=curated
(the run command does this for you:  uv run python -m src.graph.run <listing id> --data curated).
The pipeline also writes larger extra tables. Load one of those by name when you need it:

    calendar = load_table("calendar")              # one row per listing per date
    june = load_table("listings_2026-06-24")       # an earlier snapshot, for backtests
    march_2025 = load_table("listings_2025-03-11") # a 2025 snapshot. Another kind of price: see the warning below

The 2025 tables hold a different kind of price from the 2026 tables. Before comparing two listings tables,
call require_same_price_definition(table_a, table_b). It stops with an error when the kinds differ.
"""
import os

import pandas as pd

from src.common.config import REPO_ROOT

TABLE_NAMES = ["listings", "reviews", "demo_listings"]

# Tables already read from disk in this Python session: file path -> {"stamp": ..., "table": ...}.
# See read_table_file() below. Only load_tables() uses it. load_table() still reads the file every time,
# because its tables (for example the calendar) are too large to keep a second copy of.
_saved_tables = {}


def default_source():
    """Return "sample" unless the environment variable AIRBNB360_DATA says "curated".

    This is the one switch for the whole project. Every module that calls load_tables() with no
    argument follows it, so a run never mixes sample data in one agent with full data in another.
    """
    return os.environ.get("AIRBNB360_DATA", "sample")


def load_tables(source=None):
    """Return a dictionary of pandas tables. source is "sample" or "curated". Left empty, it follows default_source()."""
    if source is None:
        source = default_source()
    folder = REPO_ROOT / "data" / source
    if not folder.exists():
        raise FileNotFoundError("No data folder at %s. For full data, run the data pipeline first." % folder)

    tables = {}
    for name in TABLE_NAMES:
        file = folder / (name + ".csv")
        if file.exists():
            tables[name] = read_table_file(file)
    return tables


def read_table_file(file):
    """Read one CSV file into a table. A file that was read before, and has not changed since, is not read again.

    One run of the workflow asks for the same tables more than a hundred times (the checker asks once for
    every evidence item). Reading the full review file from disk each time made a run take about 20 seconds.
    """
    info = file.stat()                                # facts about the file on disk, without opening it
    stamp = (info.st_mtime_ns, info.st_size)          # last-changed time and size: both change when the file is rebuilt
    saved = _saved_tables.get(str(file))              # None the first time this file is asked for
    if saved is None or saved["stamp"] != stamp:      # never read, or the file changed since we read it
        saved = {"stamp": stamp, "table": pd.read_csv(file)}
        _saved_tables[str(file)] = saved
    return saved["table"].copy()                      # hand out a copy, so no caller can change another caller's table


def clear_saved_tables():
    """Forget every table kept in memory. The next load reads the files from disk again."""
    _saved_tables.clear()


def get_listing(tables, listing_id):
    """Return one listing as a dictionary, or None if the ID is not in the data."""
    listings = tables["listings"]
    rows = listings[listings["id"] == listing_id]
    if len(rows) == 0:
        return None
    return rows.iloc[0].to_dict()


def load_table(name, source="curated"):
    """Return one table by name, for example load_table("calendar") or load_table("listings_2026-06-24")."""
    file = REPO_ROOT / "data" / source / (name + ".csv")
    if not file.exists():
        raise FileNotFoundError("No table at %s. For full data, run the data pipeline first." % file)
    return pd.read_csv(file)


def require_same_price_definition(*listing_tables):
    """Stop with an error if the listing tables do not all use the same kind of price.

    Call this before comparing or pooling prices from two tables, for example two snapshots.
    A 2025 price (base nightly price) and a 2026 price (quote for a sampled stay) must never be mixed.
    """
    definitions = set()
    for table in listing_tables:
        definitions.update(table["price_definition"].unique())
    if len(definitions) > 1:
        raise ValueError("These tables use different price definitions and must not be compared: %s" % sorted(definitions))
