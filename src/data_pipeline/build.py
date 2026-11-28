"""The one command that rebuilds every data table from the source.

Run from the top folder of the repository:

    uv run python -m src.data_pipeline.build

What it does, in order:

1. Downloads the raw files listed in data/manifest.json and checks their checksums (download.py).
2. Cleans them with the rules in clean.py.
3. Writes the cleaned tables to data/curated/ (not committed to git, because the files are large).
4. Writes the schema, data-quality, and coverage report to docs/data_quality_report.md (committed).

Tables written to data/curated/:

    listings.csv                 the main snapshot (the one named in config/decisions.toml)
    reviews.csv                  every review for the main snapshot, without reviewer names or IDs
    calendar.csv                 one row per listing per date: is the night open for booking?
    neighbourhoods.csv           the official neighbourhood names
    demo_listings.csv            the 20 demo listings (copied from data/sample/)
    listings_<snapshot_id>.csv   one file for each other snapshot, used for backtests

The 2025 snapshots hold a different kind of price from the 2026 ones (see clean.py). Each gets its own
listings_<snapshot_id>.csv, and every row says which kind of price it holds in the price_definition column.
Prices of different kinds are never put in one table and never compared.
"""
import pandas as pd

from src.common.config import REPO_ROOT, load_settings
from src.data_pipeline.clean import (KNOWN_PRICE_DEFINITIONS, clean_calendar, clean_listings,
                                     clean_neighbourhoods, clean_reviews)
from src.data_pipeline.download import RAW_FOLDER, download_all
from src.data_pipeline.quality_report import write_report

CURATED_FOLDER = REPO_ROOT / "data" / "curated"
SAMPLE_FOLDER = REPO_ROOT / "data" / "sample"
REPORT_FILE = REPO_ROOT / "docs" / "data_quality_report.md"


def find_file(snapshot, name):
    """Return the path of one raw file of a snapshot, or None if the manifest does not list it."""
    for entry in snapshot["files"]:
        if entry["name"] == name:
            return RAW_FOLDER / snapshot["snapshot_id"] / name
    return None


def check_price_definition(snapshot, settings):
    """Stop if a snapshot's kind of price cannot be built safely.

    The 2025 files hold a base nightly price. The 2026 files hold a quote for one sampled stay.
    The two must never be mixed. So:
    - a kind of price this project does not know how to read is refused;
    - the main snapshot, the one every agent reads, must use the project's own kind of price.
    Any other snapshot is built into its own table, and each row is labeled with its kind of price.
    """
    definition = snapshot["price_definition"]
    if definition not in KNOWN_PRICE_DEFINITIONS:
        raise ValueError(
            "Snapshot %s has the unknown price definition '%s'. Known ones: %s. "
            "Add a cleaning rule for it in src/data_pipeline/clean.py before building it."
            % (snapshot["snapshot_id"], definition, KNOWN_PRICE_DEFINITIONS)
        )
    is_main = snapshot["snapshot_id"] == settings["data"]["snapshot_id"]
    if is_main and definition != settings["data"]["price_definition"]:
        raise ValueError(
            "The main snapshot %s has price definition '%s', but the project uses '%s'. "
            "Prices with different definitions are never mixed, so this snapshot cannot be the main one."
            % (snapshot["snapshot_id"], definition, settings["data"]["price_definition"])
        )


def build_snapshot_listings(snapshot):
    """Read and clean the listings file of one snapshot, with the cleaning rule for its kind of price."""
    raw = pd.read_csv(find_file(snapshot, "listings.csv.gz"), low_memory=False)
    return clean_listings(raw, snapshot["snapshot_id"], snapshot["price_definition"])


def main():
    settings = load_settings()
    main_id = settings["data"]["snapshot_id"]  # the snapshot every agent reads by default

    manifest = download_all()
    CURATED_FOLDER.mkdir(parents=True, exist_ok=True)
    tables = {}        # table name -> cleaned table, kept for the report
    raw_counts = {}    # numbers from the raw files that the report needs

    for snapshot in manifest["snapshots"]:
        check_price_definition(snapshot, settings)
        listings = build_snapshot_listings(snapshot)

        if snapshot["snapshot_id"] != main_id:
            # Another snapshot: only its listings are needed, for backtests. It gets its own table.
            tables["listings_" + snapshot["snapshot_id"]] = listings
            continue

        # The main snapshot: listings, reviews, calendar, neighbourhoods, and the demo list.
        demo = pd.read_csv(SAMPLE_FOLDER / "demo_listings.csv")
        listings["is_demo"] = listings["id"].isin(demo["listing_id"])  # marks the 20 demo listings
        tables["listings"] = listings
        tables["demo_listings"] = demo

        raw_reviews = pd.read_csv(find_file(snapshot, "reviews.csv.gz"))
        raw_counts["review_rows_in_source"] = len(raw_reviews)
        tables["reviews"] = clean_reviews(raw_reviews)

        tables["calendar"] = clean_calendar(pd.read_csv(find_file(snapshot, "calendar.csv.gz")))
        tables["neighbourhoods"] = clean_neighbourhoods(pd.read_csv(find_file(snapshot, "neighbourhoods.csv")))

    if "listings" not in tables:
        raise ValueError("The manifest has no snapshot with the ID %s from config/decisions.toml." % main_id)

    for name, table in tables.items():
        table.to_csv(CURATED_FOLDER / (name + ".csv"), index=False)
        print("wrote data/curated/%s.csv  (%d rows)" % (name, len(table)))

    write_report(tables, manifest, raw_counts, REPORT_FILE)
    print("wrote docs/data_quality_report.md")


if __name__ == "__main__":
    main()
