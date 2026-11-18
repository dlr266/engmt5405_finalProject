"""Cleaning rules for the Inside Airbnb files. Used by the sample builder and the full data pipeline."""
import pandas as pd

from src.common.config import load_settings

# Columns we keep from the raw listings file. Host names and host profile fields are left out on purpose.
LISTING_COLUMNS = [
    "id", "name", "neighbourhood_cleansed", "latitude", "longitude",
    "property_type", "room_type", "accommodates", "bathrooms", "bedrooms", "beds",
    "minimum_nights", "availability_30", "availability_60", "availability_90", "availability_365",
    "number_of_reviews", "number_of_reviews_ltm", "last_review",
    "review_scores_rating", "review_scores_accuracy", "review_scores_cleanliness",
    "review_scores_checkin", "review_scores_communication", "review_scores_location",
    "review_scores_value", "license", "instant_bookable", "host_is_superhost",
]


def clean_listings(raw, snapshot_id):
    """Return a tidy listings table from the raw Inside Airbnb listings file."""
    settings = load_settings()["data"]
    table = raw[LISTING_COLUMNS].copy()
    table = table.rename(columns={"neighbourhood_cleansed": "neighbourhood"})

    # Price. In the 2026 files the price is a quote for one sampled stay, divided by nights.
    table["price_per_night"] = raw["price_quote_price_per_night"]
    table["quote_checkin"] = raw["price_quote_checkin_date"]
    table["quote_checkout"] = raw["price_quote_checkout_date"]
    nights = (pd.to_datetime(raw["price_quote_checkout_date"]) - pd.to_datetime(raw["price_quote_checkin_date"])).dt.days
    table["quote_nights"] = nights

    # Label the kind of stay the quote is for, so short and long stays are never mixed.
    table["stay_type"] = "medium"
    table.loc[nights <= settings["short_stay_max_nights"], "stay_type"] = "short"
    table.loc[nights >= settings["long_stay_min_nights"], "stay_type"] = "long"
    table.loc[table["price_per_night"].isna(), "stay_type"] = "none"

    table["price_definition"] = settings["price_definition"]
    table["snapshot_id"] = snapshot_id
    return table


def clean_reviews(raw):
    """Return a tidy reviews table. Reviewer names and reviewer IDs are removed for privacy."""
    table = raw[["listing_id", "id", "date", "comments"]].copy()
    table = table.rename(columns={"id": "review_id"})
    table = table.dropna(subset=["comments"])
    return table


def clean_calendar(raw):
    """Return a tidy calendar table: one row per listing per date.

    The 2026 calendar file has no price column. It only says whether each night is open for booking.
    A closed night can be a booking or a night the host blocked. The data cannot tell them apart.
    """
    table = raw[["listing_id", "date", "available", "minimum_nights", "maximum_nights"]].copy()
    table["available"] = table["available"] == "t"  # the raw file writes "t" for true and "f" for false
    return table


def clean_neighbourhoods(raw):
    """Return the list of official neighbourhood names. The group column is empty for Chicago, so it is dropped."""
    return raw[["neighbourhood"]].sort_values("neighbourhood").reset_index(drop=True)
