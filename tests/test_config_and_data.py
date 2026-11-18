"""The settings file and the sample dataset load and have the expected shape."""
from src.common.config import load_settings
from src.common.data import get_listing, load_tables


def test_settings_have_a_section_for_each_owner():
    settings = load_settings()
    for section in ["data", "llm", "market", "pricing", "reviews", "investment", "checker"]:
        assert section in settings


def test_sample_tables_load():
    tables = load_tables()
    assert len(tables["demo_listings"]) == 20
    assert len(tables["listings"]) > 20
    assert len(tables["reviews"]) > 0


def test_every_demo_listing_is_in_the_listings_table():
    tables = load_tables()
    for listing_id in tables["demo_listings"]["listing_id"]:
        assert get_listing(tables, listing_id) is not None


def test_unknown_listing_returns_none():
    assert get_listing(load_tables(), -1) is None


def test_reviews_carry_no_reviewer_names():
    reviews = load_tables()["reviews"]
    assert list(reviews.columns) == ["listing_id", "review_id", "date", "comments"]


def test_listings_carry_no_host_names():
    listings = load_tables()["listings"]
    assert "host_name" not in listings.columns


def test_every_price_row_says_what_kind_of_price_it_is():
    listings = load_tables()["listings"]
    assert set(listings["stay_type"]) <= {"short", "medium", "long", "none"}
    assert listings["price_definition"].nunique() == 1
