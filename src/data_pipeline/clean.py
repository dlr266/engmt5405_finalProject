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


# The kinds of price this project knows how to read. Each snapshot in data/manifest.json names one of them.
QUOTE_2026 = "quote_per_night_2026"       # 2026 files: a quote for one sampled stay, divided by its nights
BASE_2025 = "base_nightly_price_2025"     # 2025 files: the host's base nightly price, as text like "$1,250.00"
KNOWN_PRICE_DEFINITIONS = [QUOTE_2026, BASE_2025]


def label_stay_type(table, nights, settings):
    """Fill the stay_type column from a number of nights: short, medium, long, or none (no price)."""
    table["stay_type"] = "medium"
    table.loc[nights <= settings["short_stay_max_nights"], "stay_type"] = "short"
    table.loc[nights >= settings["long_stay_min_nights"], "stay_type"] = "long"
    table.loc[table["price_per_night"].isna(), "stay_type"] = "none"


def add_quote_price_2026(table, raw, settings):
    """Fill the price columns for a 2026 file. The price is a quote for one sampled stay, divided by nights."""
    table["price_per_night"] = raw["price_quote_price_per_night"]
    table["quote_checkin"] = raw["price_quote_checkin_date"]
    table["quote_checkout"] = raw["price_quote_checkout_date"]
    nights = (pd.to_datetime(raw["price_quote_checkout_date"]) - pd.to_datetime(raw["price_quote_checkin_date"])).dt.days
    table["quote_nights"] = nights
    # Label the kind of stay the quote is for, so short and long stays are never mixed.
    label_stay_type(table, nights, settings)


def add_base_price_2025(table, raw, settings):
    """Fill the price columns for a 2025 file. The price is the host's base nightly price, with no stay dates."""
    text = raw["price"].astype("string")                      # for example "$1,250.00", or empty
    text = text.str.replace("$", "", regex=False)             # drop the dollar sign
    text = text.str.replace(",", "", regex=False)             # drop the thousands separator
    table["price_per_night"] = pd.to_numeric(text, errors="coerce")  # text that is not a number becomes empty
    # A 2025 file has no sampled stay, so the three quote columns stay empty. They are kept so that
    # every listings table has the same columns.
    table["quote_checkin"] = None
    table["quote_checkout"] = None
    table["quote_nights"] = float("nan")
    # With no quoted stay, the stay type comes from the shortest stay the host accepts (minimum_nights).
    # In the September 2026 file this gives the same label as the quoted stay for 98.5% of priced listings.
    label_stay_type(table, raw["minimum_nights"], settings)


def clean_listings(raw, snapshot_id, price_definition=None):
    """Return a tidy listings table from the raw Inside Airbnb listings file.

    price_definition says which kind of price the file holds (see KNOWN_PRICE_DEFINITIONS above).
    Left empty, it is the project's own definition from config/decisions.toml.
    """
    settings = load_settings()["data"]
    if price_definition is None:
        price_definition = settings["price_definition"]
    if price_definition not in KNOWN_PRICE_DEFINITIONS:
        raise ValueError("Unknown price definition '%s'. Known ones: %s" % (price_definition, KNOWN_PRICE_DEFINITIONS))

    table = raw[LISTING_COLUMNS].copy()
    table = table.rename(columns={"neighbourhood_cleansed": "neighbourhood"})

    if price_definition == BASE_2025:
        add_base_price_2025(table, raw, settings)
    else:
        add_quote_price_2026(table, raw, settings)

    # Every row says which kind of price it holds. Code that compares prices checks this column first.
    table["price_definition"] = price_definition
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
