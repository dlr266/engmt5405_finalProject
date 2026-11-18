"""Build the small sample dataset in data/sample/ from the raw snapshot files.

Run from the top folder of the repository:

    uv run python -m src.data_pipeline.make_sample

It needs the two raw files for the snapshot in data/raw/<snapshot_id>/ (see data/manifest.json):
listings.csv.gz and reviews.csv.gz. The result is always the same, because the random seed is fixed.
"""
import numpy as np
import pandas as pd

from src.common.config import REPO_ROOT, load_settings
from src.data_pipeline.clean import clean_listings, clean_reviews

SEED = 5405                 # fixed, so everyone gets the same 20 demo listings
NEARBY_PER_LISTING = 40     # keep at most this many neighbours for each demo listing
REVIEWS_PER_LISTING = 50    # keep at most this many recent reviews for each demo listing


def distance_km(lat, lon, all_lat, all_lon):
    """Distance in kilometres from one point to every listing (haversine formula)."""
    lat1, lon1 = np.radians(lat), np.radians(lon)
    lat2, lon2 = np.radians(all_lat), np.radians(all_lon)
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def find_nearby(listings, listing_id, max_km):
    """Return the other listings with the same room type within max_km, nearest first."""
    me = listings[listings["id"] == listing_id].iloc[0]
    others = listings[(listings["room_type"] == me["room_type"]) & (listings["id"] != listing_id)].copy()
    others["distance_km"] = distance_km(me["latitude"], me["longitude"], others["latitude"], others["longitude"])
    return others[others["distance_km"] <= max_km].sort_values("distance_km")


def pick(candidates, count, demo_case, one_per_neighbourhood=False):
    """Pick `count` listings at random (fixed seed) and label why they were chosen."""
    shuffled = candidates.sample(frac=1, random_state=SEED)
    if one_per_neighbourhood:
        shuffled = shuffled.drop_duplicates(subset="neighbourhood")
    chosen = shuffled.head(count)[["id", "neighbourhood", "room_type"]].copy()
    chosen["demo_case"] = demo_case
    return chosen


def main():
    settings = load_settings()
    snapshot_id = settings["data"]["snapshot_id"]
    max_km = settings["market"]["max_distance_km"]
    raw_folder = REPO_ROOT / "data" / "raw" / snapshot_id

    listings = clean_listings(pd.read_csv(raw_folder / "listings.csv.gz", low_memory=False), snapshot_id)
    reviews = clean_reviews(pd.read_csv(raw_folder / "reviews.csv.gz"))

    # Typical listings: an entire home or private room with a short-stay price, a license number,
    # plenty of reviews, and a price that is not extreme.
    low, high = listings["price_per_night"].quantile([0.05, 0.95])
    usual_room = listings["room_type"].isin(["Entire home/apt", "Private room"])
    has_reviews = listings["number_of_reviews"] >= 30
    has_license = listings["license"].notna()
    short_price = (listings["stay_type"] == "short") & listings["price_per_night"].between(low, high)

    # The demo set: 14 normal listings and 6 that exercise our test cases.
    groups = [
        pick(listings[usual_room & has_reviews & has_license & short_price], 14, "normal", one_per_neighbourhood=True),
        pick(listings[usual_room & has_reviews & ~has_license & short_price], 2, "no_license"),
        pick(listings[usual_room & has_reviews & has_license & (listings["stay_type"] == "none")], 1, "no_price"),
        pick(listings[usual_room & (listings["number_of_reviews"] == 0) & short_price], 1, "no_reviews"),
        pick(listings[usual_room & has_reviews & has_license & (listings["stay_type"] == "long")], 1, "long_stay_quote"),
    ]

    # One listing with fewer than five neighbours of the same room type.
    isolated = listings[usual_room & (listings["number_of_reviews"] >= 10) & short_price].sample(frac=1, random_state=SEED)
    for listing_id in isolated["id"]:
        if len(find_nearby(listings, listing_id, max_km)) < settings["market"]["min_comparables"]:
            groups.append(pick(listings[listings["id"] == listing_id], 1, "few_comparables"))
            break

    demo = pd.concat(groups).rename(columns={"id": "listing_id"}).reset_index(drop=True)

    # Keep the demo listings plus their nearest neighbours.
    keep_ids = set(demo["listing_id"])
    for listing_id in demo["listing_id"]:
        keep_ids.update(find_nearby(listings, listing_id, max_km).head(NEARBY_PER_LISTING)["id"])
    sample_listings = listings[listings["id"].isin(keep_ids)].copy()
    sample_listings["is_demo"] = sample_listings["id"].isin(demo["listing_id"])

    # Keep the most recent reviews for each demo listing.
    sample_reviews = reviews[reviews["listing_id"].isin(demo["listing_id"])]
    sample_reviews = sample_reviews.sort_values("date", ascending=False).groupby("listing_id").head(REVIEWS_PER_LISTING)
    sample_reviews = sample_reviews.sort_values(["listing_id", "date"])

    out_folder = REPO_ROOT / "data" / "sample"
    out_folder.mkdir(parents=True, exist_ok=True)
    demo.to_csv(out_folder / "demo_listings.csv", index=False)
    sample_listings.sort_values("id").to_csv(out_folder / "listings.csv", index=False)
    sample_reviews.to_csv(out_folder / "reviews.csv", index=False)
    print("demo listings:", len(demo), "| listings:", len(sample_listings), "| reviews:", len(sample_reviews))


if __name__ == "__main__":
    main()
