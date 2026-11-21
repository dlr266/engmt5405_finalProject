"""Market Intelligence agent. Owner: Jiwon Park.

This is a placeholder. It returns a valid but empty result so the workflow can run end to end.
The owner replaces the body of run() with the real agent, which finds comparable listings and describes the nearby market.
Keep the function name and the shape of the result (see docs/contracts.md).
"""


"""Market Intelligence: comparables, supply, availability and market changes."""

import math
from functools import lru_cache

import pandas as pd

from src.common.config import REPO_ROOT, load_settings
from src.common.contracts import make_evidence, make_result, make_source
from src.common.data import default_source, load_table, load_tables


def valid_number(value):
    """Check whether a value is a finite number."""
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def distance_km(lat1, lon1, lat2, lon2):
    """Calculate approximate straight-line distance on the Earth."""
    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )
    value = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(
        math.sqrt(max(0.0, min(1.0, value)))
    )


@lru_cache(maxsize=2)
def _read_calendar_cached(path, snapshot, modified_ns, size):
    """Read and prepare a calendar once per file version and snapshot."""
    calendar = pd.read_csv(
        path,
        usecols=["listing_id", "date", "available"],
    )

    if calendar.duplicated(["listing_id", "date"]).any():
        raise ValueError("Duplicate calendar records")

    dates = pd.to_datetime(calendar["date"], errors="raise")
    if dates.isna().any():
        raise ValueError("Missing calendar dates")

    calendar["month"] = dates.dt.strftime("%Y-%m")
    calendar["open"] = (
        calendar["available"]
        .astype(str)
        .str.lower()
        .map({
            "true": 1, "false": 0,
            "t": 1, "f": 0,
            "1": 1, "0": 0,
        })
    )

    if calendar["open"].isna().any():
        raise ValueError("Invalid availability values")

    # Store compact listing/month totals rather than all daily records.
    return (
        calendar.groupby(["listing_id", "month"], as_index=False)
        .agg(
            open_nights=("open", "sum"),
            recorded_nights=("open", "count"),
        )
    )


def load_calendar_months(snapshot, source="curated"):
    """Reuse cached monthly totals; reload when the source file changes."""
    path = (REPO_ROOT / "data" / source / "calendar.csv").resolve()
    metadata = path.stat()
    return _read_calendar_cached(
        str(path),
        str(snapshot),
        metadata.st_mtime_ns,
        metadata.st_size,
    ).copy()


def clear_calendar_cache():
    """Clear cached calendar data, for tests or manual refresh."""
    _read_calendar_cached.cache_clear()


def find_nearby(listings, target, settings):
    """Find eligible nearby listings, excluding the target itself."""
    rows = listings[listings["id"] != target["id"]].copy()

    for column in ["latitude", "longitude", "accommodates"]:
        rows[column] = pd.to_numeric(rows[column], errors="coerce")

    rows = rows[
        rows["latitude"].between(-90, 90)
        & rows["longitude"].between(-180, 180)
        & (rows["accommodates"] > 0)
        & (
            (rows["accommodates"] - target["accommodates"]).abs()
            <= settings["max_capacity_difference"]
        )
    ].copy()

    if settings["same_room_type"]:
        rows = rows[
            rows["room_type"] == target["room_type"]
        ].copy()

    rows["distance_km"] = [
        distance_km(
            target["latitude"], target["longitude"], latitude, longitude
        )
        for latitude, longitude in zip(
            rows["latitude"], rows["longitude"]
        )
    ]

    return rows[
        rows["distance_km"] <= settings["max_distance_km"]
    ].sort_values(["distance_km", "id"], kind="stable")


def select_valid_prices(rows, price_definition):
    """Keep valid short-stay quotes with the same price definition."""
    rows = rows.copy()
    rows["price_per_night"] = pd.to_numeric(
        rows["price_per_night"], errors="coerce"
    )
    return rows[
        (rows["stay_type"] == "short")
        & (rows["price_definition"] == price_definition)
        & rows["price_per_night"].map(valid_number)
        & (rows["price_per_night"] > 0)
    ].copy()


def run(state):
    """Return market analysis using the team's existing result contract."""
    settings = load_settings()["market"]
    snapshot = str(state["snapshot_id"])
    evidence = []
    flags = []
    assumptions = [
        "Advertised quotes are not realized revenue.",
        "Quotes may cover different stay dates and lengths.",
        "Only short-stay quotes with the same price definition are compared.",
        "Coordinates are approximate; distances are straight-line estimates.",
        "Comparables are ranked by distance, then listing ID.",
        "Supply counts refer to listings meeting the configured comparison rules.",
        "Monthly calendar openness is not occupancy or proven recurring seasonality.",
    ]

    def finish(message):
        return make_result(
            agent="market",
            recommendation=message,
            evidence=evidence,
            assumptions=assumptions,
            uncertainty="high" if flags else "medium",
            flags=flags,
        )

    def add_evidence(
        claim_id, label, rows, column, calculation, source_snapshot=None
    ):
        if rows.empty:
            return None

        values = rows[column].dropna()
        if values.empty and calculation != "count":
            return None

        if calculation == "count":
            value = int(values.count())
        elif calculation == "value":
            if len(values) != 1:
                raise ValueError("A value claim requires exactly one row")
            value = values.iloc[0]
        else:
            value = getattr(values, calculation)()

        if hasattr(value, "item"):
            value = value.item()

        units = {
            "price_per_night": "USD per night",
            "latitude": "degrees",
            "longitude": "degrees",
            "accommodates": "guests",
        }
        unit = "listings" if calculation == "count" else units.get(column, "")

        evidence.append(
            make_evidence(
                claim_id, label, value, unit, "observed",
                make_source(
                    source_snapshot or snapshot,
                    "listings",
                    column,
                    [int(x) for x in rows["id"]],
                    calculation,
                ),
            )
        )
        return value

    listings = load_tables()["listings"].copy()

    if listings["id"].duplicated().any():
        flags.append("duplicate_listing_ids")
        return finish("Duplicate listing IDs prevent reliable comparison.")

    if not (listings["snapshot_id"].astype(str) == snapshot).all():
        flags.append("snapshot_mismatch")
        return finish("Loaded listings do not match the requested snapshot.")

    target_rows = listings[listings["id"] == state["listing_id"]].copy()
    if target_rows.empty:
        flags.append("target_not_found")
        return finish("The target listing was not found.")

    target = target_rows.iloc[0].to_dict()
    numeric_attributes = ["latitude", "longitude", "accommodates"]

    if any(
        not valid_number(target.get(column))
        for column in numeric_attributes
    ):
        flags.append("invalid_target_attributes")
        return finish("The target lacks valid location or capacity information.")

    for column in numeric_attributes:
        target[column] = float(target[column])

    if (
        not -90 <= target["latitude"] <= 90
        or not -180 <= target["longitude"] <= 180
        or target["accommodates"] <= 0
        or pd.isna(target.get("room_type"))
        or pd.isna(target.get("price_definition"))
    ):
        flags.append("invalid_target_attributes")
        return finish("The target has invalid or missing comparison attributes.")

    using_sample = default_source() == "sample"
    if using_sample:
        flags.append("sample_data_only")
        assumptions.append(
            "Counts describe the supplied sample, not total market supply."
        )

    nearby = find_nearby(listings, target, settings)
    nearby_count = add_evidence(
        "market.nearby_count", "Nearby matching supply in loaded data",
        nearby, "id", "count",
    )
    if nearby.empty:
        flags.append("no_nearby_comparables")

    priced = select_valid_prices(nearby, target["price_definition"])
    comparables = priced.head(settings["max_comparables"])

    if len(comparables) < settings["min_comparables"]:
        flags.append("few_comparables")

    if comparables.empty:
        flags.append("no_comparable_short_stay_prices")
        message = "No comparable short-stay prices were found."
    else:
        count = add_evidence(
            "market.comparable_count", "Selected priced comparables",
            comparables, "id", "count",
        )
        statistics = {
            calculation: add_evidence(
                f"market.{calculation}_price",
                f"{calculation.title()} comparable asking price",
                comparables, "price_per_night", calculation,
            )
            for calculation in ["median", "mean", "min", "max"]
        }
        message = (
            f"Selected {count} priced comparables. "
            f"The median asking price is ${statistics['median']:.2f} per night; "
            f"the observed range is ${statistics['min']:.2f} "
            f"to ${statistics['max']:.2f}."
        )

        for listing_id in comparables["id"]:
            row = comparables[comparables["id"] == listing_id]
            for column in [
                "price_per_night", "latitude", "longitude",
                "room_type", "accommodates",
            ]:
                add_evidence(
                    f"market.comp_{int(listing_id)}_{column}",
                    f"Comparable {column}", row, column, "value",
                )

        own_price = select_valid_prices(
            target_rows, target["price_definition"]
        )
        if own_price.empty:
            flags.append("target_has_no_valid_short_stay_price")
            message += " The target has no valid short-stay price for comparison."
        else:
            price = add_evidence(
                "market.target_price", "Target asking price",
                own_price, "price_per_night", "value",
            )
            median = statistics["median"]
            position = (
                "above" if price > median
                else "below" if price < median
                else "equal to"
            )
            message += (
                f" The target asking price of ${price:.2f}"
                f" is {position} the comparable median."
            )

    if nearby_count is not None:
        message += (
            f" The loaded data contain {nearby_count}"
            " nearby listings meeting the comparison criteria."
        )

    if using_sample:
        flags.extend([
            "calendar_not_loaded_in_sample",
            "history_not_loaded_in_sample",
        ])
    else:
        try:
            monthly = load_calendar_months(snapshot)
            monthly = monthly[
                monthly["listing_id"].isin(nearby["id"])
            ].copy()
            monthly_results = []

            for month, group in monthly.groupby("month"):
                share = float(
                    group["open_nights"].sum()
                    / group["recorded_nights"].sum()
                )
                ids = sorted(int(x) for x in group["listing_id"].unique())
                evidence.append(
                    make_evidence(
                        f"market.open_share_{month}",
                        f"Share of recorded nights open in {month}",
                        share,
                        "share",
                        "observed",
                        make_source(
                            snapshot, "calendar", "available", ids,
                            f"monthly_open_share:{month}",
                        ),
                    )
                )
                monthly_results.append((month, share))

            if monthly_results:
                # Verification belongs to the checker. Do not impose a
                # permanent high-uncertainty flag on valid market results.
                monthly_text = "; ".join(
                    f"{month}: {share:.1%}"
                    for month, share in monthly_results
                )
                message += (
                    " Monthly open-night shares are " + monthly_text
                    + ". These describe availability, not actual occupancy"
                    " or proven recurring seasonality."
                )
            else:
                flags.append("no_calendar_data_for_nearby_listings")

            assumptions.append(
                "Monthly shares use recorded listing-nights."
                " Boundary months may be partial."
                " Closed nights may be booked or blocked by the host."
            )

        except (OSError, KeyError, ValueError):
            flags.append("calendar_data_missing_or_invalid")

        history_snapshot = settings.get(
            "history_snapshot_id", "2026-06-24"
        )
        try:
            historical = load_table(
                f"listings_{history_snapshot}", "curated"
            )
            if historical["id"].duplicated().any():
                raise ValueError("Duplicate historical listing IDs")
            if not (
                historical["snapshot_id"].astype(str) == history_snapshot
            ).all():
                raise ValueError("Historical snapshot mismatch")

            historical_nearby = find_nearby(
                historical, target, settings
            )
            previous_count = add_evidence(
                "market.previous_nearby_count",
                "Earlier nearby matching supply",
                historical_nearby, "id", "count", history_snapshot,
            )
            if previous_count is not None and nearby_count is not None:
                message += (
                    f" Nearby matching supply was {previous_count}"
                    f" in {history_snapshot} and {nearby_count} in {snapshot}."
                )
            elif historical_nearby.empty:
                flags.append("no_historical_nearby_matches")

            previous_prices = select_valid_prices(
                historical_nearby, target["price_definition"]
            )
            matched_ids = set(previous_prices["id"]) & set(priced["id"])

            if len(matched_ids) < settings["min_comparables"]:
                flags.append("few_historical_price_matches")

            if matched_ids:
                previous = previous_prices[
                    previous_prices["id"].isin(matched_ids)
                ]
                current = priced[priced["id"].isin(matched_ids)]

                old_median = add_evidence(
                    "market.previous_matched_median",
                    "Earlier median quote for matched listings",
                    previous, "price_per_night", "median", history_snapshot,
                )
                new_median = add_evidence(
                    "market.current_matched_median",
                    "Current median quote for matched listings",
                    current, "price_per_night", "median",
                )
                count = add_evidence(
                    "market.historical_match_count",
                    "Listings with valid quotes in both snapshots",
                    current, "id", "count",
                )
                message += (
                    f" For {count} listings with comparable short-stay quotes"
                    f" in both snapshots, the median was ${old_median:.2f}"
                    f" in {history_snapshot} and ${new_median:.2f}"
                    f" in {snapshot}."
                )
            else:
                flags.append("no_historical_price_matches")

            assumptions.append(
                "Historical comparisons hold the target location and matching"
                " rules fixed. Quote dates, stay lengths and attributes may"
                " differ. This is not a same-stay price index."
            )
        except (OSError, KeyError, ValueError):
            flags.append("historical_data_missing_or_invalid")

    message += " This is market context, not a date-specific pricing recommendation."
    return finish(message)
