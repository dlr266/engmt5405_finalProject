"""Offline tests for the Market Intelligence agent."""

from unittest.mock import patch

import pandas as pd
import pytest

from src.agents import market
from src.common.contracts import find_result_problems


SNAPSHOT = "2026-09-19"
HISTORY = "2026-06-24"

SETTINGS = {
    "same_room_type": True,
    "max_distance_km": 1.0,
    "max_capacity_difference": 2,
    "max_comparables": 20,
    "min_comparables": 5,
    "history_snapshot_id": HISTORY,
}


def listing(listing_id, **changes):
    row = {
        "id": listing_id,
        "latitude": 41.88,
        "longitude": -87.63,
        "accommodates": 2,
        "room_type": "Private room",
        "price_definition": "quote_per_night_2026",
        "snapshot_id": SNAPSHOT,
        "stay_type": "short",
        "price_per_night": 100.0 + listing_id,
    }
    row.update(changes)
    return row


def claims(result):
    return {
        item["claim_id"]: item
        for item in result["evidence"]
    }


@pytest.fixture(autouse=True)
def reset_cache():
    market.clear_calendar_cache()
    yield
    market.clear_calendar_cache()


@pytest.fixture
def execute(monkeypatch):
    def run(rows, source="sample", history=None, calendar=None):
        monkeypatch.setattr(
            market, "load_tables",
            lambda: {"listings": pd.DataFrame(rows)},
        )
        monkeypatch.setattr(
            market, "load_settings",
            lambda: {"market": SETTINGS.copy()},
        )
        monkeypatch.setattr(market, "default_source", lambda: source)

        def historical_table(name, source):
            if history is None:
                raise FileNotFoundError(name)
            return pd.DataFrame(history)

        def monthly_table(snapshot, source="curated"):
            if calendar is None:
                raise FileNotFoundError("calendar")
            return calendar.copy()

        monkeypatch.setattr(market, "load_table", historical_table)
        monkeypatch.setattr(market, "load_calendar_months", monthly_table)

        result = market.run({
            "listing_id": 1,
            "snapshot_id": SNAPSHOT,
        })
        assert find_result_problems(result) == []
        return result

    return run


def test_target_excluded_and_median_correct(execute):
    result = execute([
        listing(1, price_per_night=999),
        listing(2, price_per_night=100),
        listing(3, price_per_night=200),
    ])
    item = claims(result)["market.median_price"]
    assert item["value"] == 150
    assert item["source"]["listing_ids"] == [2, 3]


def test_room_capacity_and_distance_filters(execute):
    result = execute([
        listing(1),
        listing(2),
        listing(3, room_type="Entire home/apt"),
        listing(4, accommodates=5),
        listing(5, latitude=42.88),
    ])
    assert claims(result)["market.comparable_count"]["value"] == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"price_per_night": None},
        {"price_per_night": -10},
        {"price_per_night": float("inf")},
        {"stay_type": "long"},
        {"price_definition": "old_definition"},
    ],
)
def test_unsuitable_quotes_excluded(execute, changes):
    result = execute([
        listing(1),
        listing(2),
        listing(3, **changes),
    ])
    assert claims(result)["market.comparable_count"]["value"] == 1


def test_no_neighbors_returns_flag(execute):
    result = execute([listing(1)])
    assert "no_nearby_comparables" in result["flags"]
    assert "market.median_price" not in claims(result)


def test_invalid_target_returns_flag(execute):
    result = execute([listing(1, latitude=None)])
    assert "invalid_target_attributes" in result["flags"]


def test_duplicate_ids_rejected(execute):
    result = execute([listing(1), listing(2), listing(2)])
    assert "duplicate_listing_ids" in result["flags"]


def test_snapshot_mismatch_rejected(execute):
    result = execute([listing(1, snapshot_id=HISTORY)])
    assert "snapshot_mismatch" in result["flags"]


def test_missing_target_price_preserves_market_analysis(execute):
    result = execute([
        listing(1, price_per_night=None),
        listing(2),
    ])
    assert "market.median_price" in claims(result)
    assert "target_has_no_valid_short_stay_price" in result["flags"]


def test_comparable_limit_and_stable_order(execute):
    rows = [listing(i) for i in range(1, 30)]
    first = claims(execute(rows))["market.median_price"]
    second = claims(execute(list(reversed(rows))))["market.median_price"]
    assert first == second
    assert len(first["source"]["listing_ids"]) == 20


def test_distance_known_value():
    assert market.distance_km(0, 0, 0, 1) == pytest.approx(
        111.195, abs=0.01
    )


def test_valid_full_data_not_always_high(execute):
    rows = [listing(i) for i in range(1, 7)]
    history = [
        listing(i, snapshot_id=HISTORY, price_per_night=80)
        for i in range(2, 7)
    ]
    calendar = pd.DataFrame({
        "listing_id": list(range(2, 7)),
        "month": ["2026-10"] * 5,
        "open_nights": [1, 1, 1, 1, 1],
        "recorded_nights": [2, 2, 2, 2, 2],
    })

    result = execute(rows, "curated", history, calendar)
    values = claims(result)

    assert result["uncertainty"] == "medium"
    assert result["flags"] == []
    assert "monthly_calculation_not_supported_by_checker" not in result["flags"]
    assert values["market.open_share_2026-10"]["value"] == 0.5
    assert values["market.previous_matched_median"]["value"] == 80
    assert values["market.current_matched_median"]["value"] == 104


def test_few_comparables_still_high(execute):
    result = execute([listing(1), listing(2)])
    assert "few_comparables" in result["flags"]
    assert result["uncertainty"] == "high"


def test_optional_missing_data_still_flagged(execute):
    result = execute(
        [listing(i) for i in range(1, 7)],
        source="curated",
    )
    assert "calendar_data_missing_or_invalid" in result["flags"]
    assert "historical_data_missing_or_invalid" in result["flags"]


def test_monthly_share_weighted_by_recorded_nights(execute):
    calendar = pd.DataFrame({
        "listing_id": [2, 3, 99],
        "month": ["2026-10"] * 3,
        "open_nights": [1, 0, 100],
        "recorded_nights": [1, 3, 100],
    })
    result = execute(
        [listing(1), listing(2), listing(3)],
        source="curated",
        calendar=calendar,
    )
    assert claims(result)["market.open_share_2026-10"]["value"] == 0.25


def test_calendar_cached_and_copy_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "REPO_ROOT", tmp_path)
    folder = tmp_path / "data" / "curated"
    folder.mkdir(parents=True)
    path = folder / "calendar.csv"
    path.write_text(
        "listing_id,date,available\n"
        "2,2026-10-01,true\n"
        "2,2026-10-02,false\n",
        encoding="utf-8",
    )

    with patch.object(
        market.pd, "read_csv", wraps=pd.read_csv
    ) as reader:
        first = market.load_calendar_months(SNAPSHOT)
        first.loc[0, "open_nights"] = 999
        second = market.load_calendar_months(SNAPSHOT)

    assert reader.call_count == 1
    assert second.loc[0, "open_nights"] == 1
    assert second.loc[0, "recorded_nights"] == 2


def test_calendar_reload_when_file_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "REPO_ROOT", tmp_path)
    folder = tmp_path / "data" / "curated"
    folder.mkdir(parents=True)
    path = folder / "calendar.csv"
    path.write_text(
        "listing_id,date,available\n2,2026-10-01,true\n",
        encoding="utf-8",
    )

    with patch.object(
        market.pd, "read_csv", wraps=pd.read_csv
    ) as reader:
        market.load_calendar_months(SNAPSHOT)
        with path.open("a", encoding="utf-8") as file:
            file.write("2,2026-10-02,false\n")
        updated = market.load_calendar_months(SNAPSHOT)

    assert reader.call_count == 2
    assert updated.loc[0, "recorded_nights"] == 2


def test_duplicate_calendar_records_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "REPO_ROOT", tmp_path)
    folder = tmp_path / "data" / "curated"
    folder.mkdir(parents=True)
    (folder / "calendar.csv").write_text(
        "listing_id,date,available\n"
        "2,2026-10-01,true\n"
        "2,2026-10-01,false\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate calendar"):
        market.load_calendar_months(SNAPSHOT)