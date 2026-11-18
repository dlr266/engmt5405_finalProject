"""Load the data tables.

    from src.common.data import load_tables
    tables = load_tables()            # the small sample that is committed to the repository
    listings = tables["listings"]     # one row per listing (the 20 demo listings and their neighbours)
    reviews = tables["reviews"]       # recent reviews for the 20 demo listings
    demo = tables["demo_listings"]    # the 20 demo listing IDs and why each one was chosen

The full tables arrive with the data pipeline (task 2.1). Then use load_tables("curated").
"""
import pandas as pd

from src.common.config import REPO_ROOT

TABLE_NAMES = ["listings", "reviews", "demo_listings"]


def load_tables(source="sample"):
    """Return a dictionary of pandas tables. source is "sample" or "curated"."""
    folder = REPO_ROOT / "data" / source
    if not folder.exists():
        raise FileNotFoundError("No data folder at %s. For full data, run the data pipeline first." % folder)

    tables = {}
    for name in TABLE_NAMES:
        file = folder / (name + ".csv")
        if file.exists():
            tables[name] = pd.read_csv(file)
    return tables


def get_listing(tables, listing_id):
    """Return one listing as a dictionary, or None if the ID is not in the data."""
    listings = tables["listings"]
    rows = listings[listings["id"] == listing_id]
    if len(rows) == 0:
        return None
    return rows.iloc[0].to_dict()
