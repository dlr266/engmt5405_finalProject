"""The settings file and the sample dataset load and have the expected shape."""
import pandas as pd

from src.common import data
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


def count_file_reads(monkeypatch):
    """Replace pandas.read_csv with a version that also counts its calls. Returns the list the calls are added to."""
    calls = []
    real_read_csv = pd.read_csv

    def counting_read_csv(file, *args, **kwargs):
        calls.append(str(file))
        return real_read_csv(file, *args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", counting_read_csv)
    return calls


def test_tables_are_read_from_disk_only_once(monkeypatch):
    data.clear_saved_tables()                 # start with nothing kept in memory
    calls = count_file_reads(monkeypatch)
    first = load_tables("sample")
    assert len(calls) == 3                    # listings, reviews and demo_listings, one read each
    second = load_tables("sample")
    assert len(calls) == 3                    # the second load reads no file
    assert first["listings"].equals(second["listings"])


def test_changing_a_loaded_table_does_not_change_the_next_load():
    tables = load_tables("sample")
    tables["listings"]["price_per_night"] = -1   # a careless caller overwrites a column
    fresh = load_tables("sample")
    assert (fresh["listings"]["price_per_night"] == -1).sum() == 0


def test_a_file_that_changed_on_disk_is_read_again(tmp_path):
    file = tmp_path / "small.csv"
    file.write_text("id,price\n1,100\n")
    assert len(data.read_table_file(file)) == 1
    file.write_text("id,price\n1,100\n2,250\n")   # the pipeline rebuilt the file: it is longer now
    assert len(data.read_table_file(file)) == 2


def test_clear_saved_tables_forces_a_new_read(monkeypatch):
    load_tables("sample")
    data.clear_saved_tables()
    calls = count_file_reads(monkeypatch)
    load_tables("sample")
    assert len(calls) == 3
