"""The data pipeline: download check, cleaning rules, and the report. No network and no raw data needed."""
import json

import pandas as pd
import pytest

from src.common.data import load_tables, require_same_price_definition
from src.data_pipeline import build, download
from src.data_pipeline.clean import clean_calendar, clean_listings, clean_neighbourhoods, clean_reviews
from src.data_pipeline.quality_report import build_report


def make_manifest(tmp_path, sha256=None):
    """Write a tiny source file and a manifest that points at it. Return (manifest file, raw folder)."""
    source = tmp_path / "source.csv"
    source.write_text("id,name\n1,first\n")
    entry = {"name": "listings.csv", "url": source.as_uri()}  # a file:// address, so no network is used
    if sha256:
        entry["sha256"] = sha256
    manifest = {"snapshots": [{"snapshot_id": "2026-09-19", "price_definition": "quote_per_night_2026", "files": [entry]}]}
    manifest_file = tmp_path / "manifest.json"
    manifest_file.write_text(json.dumps(manifest))
    return manifest_file, tmp_path / "raw"


def test_checksum_is_the_known_sha256(tmp_path):
    file = tmp_path / "hello.txt"
    file.write_text("hello")
    assert download.sha256_of_file(file) == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"


def test_first_download_records_the_checksum(tmp_path):
    manifest_file, raw_folder = make_manifest(tmp_path)
    manifest = download.download_all(manifest_file, raw_folder)
    entry = manifest["snapshots"][0]["files"][0]
    saved = raw_folder / "2026-09-19" / "listings.csv"
    assert saved.exists()
    assert entry["sha256"] == download.sha256_of_file(saved)
    assert entry["bytes"] == saved.stat().st_size
    assert json.loads(manifest_file.read_text())["snapshots"][0]["files"][0]["sha256"] == entry["sha256"]


def test_download_stops_when_the_source_file_changed(tmp_path):
    manifest_file, raw_folder = make_manifest(tmp_path, sha256="0" * 64)  # a checksum that cannot match
    with pytest.raises(ValueError, match="Checksum mismatch"):
        download.download_all(manifest_file, raw_folder)


def raw_listings():
    """Three raw listings: a short stay, a long stay, and one with no price."""
    table = pd.DataFrame({"id": [1, 2, 3], "host_name": ["Ann", "Bo", "Cy"]})
    for column in ["name", "neighbourhood_cleansed", "latitude", "longitude", "property_type", "room_type",
                   "accommodates", "bathrooms", "bedrooms", "beds", "minimum_nights", "availability_30",
                   "availability_60", "availability_90", "availability_365", "number_of_reviews",
                   "number_of_reviews_ltm", "last_review", "review_scores_rating", "review_scores_accuracy",
                   "review_scores_cleanliness", "review_scores_checkin", "review_scores_communication",
                   "review_scores_location", "review_scores_value", "license", "instant_bookable",
                   "host_is_superhost"]:
        table[column] = "x"  # the values of these columns do not matter for the tests
    table["price_quote_price_per_night"] = [100.0, 60.0, None]
    table["price_quote_checkin_date"] = ["2026-09-20", "2026-09-20", "2026-09-20"]
    table["price_quote_checkout_date"] = ["2026-09-22", "2026-10-22", "2026-09-22"]
    return table


def test_clean_listings_labels_the_stay_type_and_drops_host_names():
    table = clean_listings(raw_listings(), "2026-09-19")
    assert list(table["stay_type"]) == ["short", "long", "none"]
    assert list(table["quote_nights"]) == [2, 32, 2]
    assert "host_name" not in table.columns
    assert set(table["price_definition"]) == {"quote_per_night_2026"}


def test_clean_reviews_removes_reviewer_details_and_empty_text():
    raw = pd.DataFrame({"listing_id": [1, 1], "id": [10, 11], "date": ["2026-01-01", "2026-01-02"],
                        "reviewer_id": [7, 8], "reviewer_name": ["Ann", "Bo"], "comments": ["Great stay", None]})
    table = clean_reviews(raw)
    assert list(table.columns) == ["listing_id", "review_id", "date", "comments"]
    assert len(table) == 1


def test_clean_calendar_turns_t_and_f_into_true_and_false():
    raw = pd.DataFrame({"listing_id": [1, 1], "date": ["2026-09-20", "2026-09-21"], "available": ["t", "f"],
                        "minimum_nights": [2, 2], "maximum_nights": [30, 30]})
    assert list(clean_calendar(raw)["available"]) == [True, False]


def test_clean_neighbourhoods_keeps_only_the_names():
    raw = pd.DataFrame({"neighbourhood_group": [None, None], "neighbourhood": ["Uptown", "Loop"]})
    assert list(clean_neighbourhoods(raw)["neighbourhood"]) == ["Loop", "Uptown"]


def test_build_refuses_a_snapshot_with_another_price_definition():
    settings = {"data": {"price_definition": "quote_per_night_2026"}}
    old = {"snapshot_id": "2025-09-22", "price_definition": "base_nightly_price_2025", "files": []}
    with pytest.raises(ValueError, match="never mixed"):
        build.check_price_definition(old, settings)


def test_mixing_price_definitions_is_blocked():
    listings = load_tables()["listings"]
    require_same_price_definition(listings, listings)  # same definition: no error
    other = listings.copy()
    other["price_definition"] = "base_nightly_price_2025"
    with pytest.raises(ValueError, match="different price definitions"):
        require_same_price_definition(listings, other)


def test_report_builds_from_the_sample_tables():
    """Build the report from the committed sample, with a small made-up calendar and manifest."""
    tables = load_tables()
    listings = tables["listings"]
    tables["calendar"] = pd.DataFrame({"listing_id": listings["id"], "date": "2026-09-20", "available": True,
                                       "minimum_nights": 1, "maximum_nights": 30})
    tables["neighbourhoods"] = pd.DataFrame({"neighbourhood": sorted(listings["neighbourhood"].unique())})
    tables["listings_2026-06-24"] = listings.drop(columns="is_demo").assign(snapshot_id="2026-06-24")
    manifest = {"source": "test", "source_page": "test", "license": "test", "snapshots": [
        {"snapshot_id": "2026-09-19", "files": [{"name": "listings.csv.gz", "bytes": 1, "sha256": "a" * 64,
                                                 "downloaded_utc": "2026-11-18"}]}]}
    raw_counts = {"review_rows_in_source": len(tables["reviews"])}

    report = build_report(tables, manifest, raw_counts)
    for heading in ["## 1. Sources", "## 2. Tables written", "## 3. Schema", "## 4. Data quality",
                    "## 5. Coverage", "## 6. Earlier snapshots"]:
        assert heading in report
    assert "`host_name` in the table: no" in report
    assert "median change in price per night from 2026-06-24 to 2026-09-19 is +0.0%" in report  # same prices twice
    assert build_report(tables, manifest, raw_counts) == report  # the same input always gives the same report
