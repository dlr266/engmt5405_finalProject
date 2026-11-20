"""Market Intelligence agent. Owner: Jiwon Park.

This is a placeholder. It returns a valid but empty result so the workflow can run end to end.
The owner replaces the body of run() with the real agent, which finds comparable listings and describes the nearby market.
Keep the function name and the shape of the result (see docs/contracts.md).
"""
"""Market Intelligence: comparable listings and asking-price evidence."""

import math

import pandas as pd

from src.common.config import load_settings
from src.common.contracts import make_evidence, make_result, make_source
from src.common.data import default_source, load_tables


def distance_km(lat1, lon1, lat2, lon2):
    """Approximate great-circle distance between two coordinates."""
    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def valid_number(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def run(state):
    settings = load_settings()["market"]
    snapshot = state["snapshot_id"]
    evidence = []
    flags = []
    assumptions = [
        "Prices are advertised quotes, not realized revenue.",
        "Quotes may cover different stay dates and lengths.",
        "Coordinates are approximate; distances are straight-line estimates.",
        "Comparables are ranked by distance, then listing ID.",
        "Only short-stay quotes with the same price definition are compared.",
    ]

    if default_source() == "sample":
        flags.append("sample_data_only")
        assumptions.append(
            "Counts describe the supplied sample, not total neighborhood supply."
        )

    def result(message, uncertainty="high"):
        return make_result(
            agent="market",
            recommendation=message,
            evidence=evidence,
            assumptions=assumptions,
            uncertainty=uncertainty,
            flags=flags,
        )

    tables = load_tables()
    listings = tables["listings"].copy()
    target_rows = listings[listings["id"] == state["listing_id"]]

    if len(target_rows) != 1:
        flags.append("target_missing_or_duplicate")
        return result("The target listing could not be identified uniquely.")

    target = target_rows.iloc[0]
    if str(target["snapshot_id"]) != str(snapshot):
        flags.append("snapshot_mismatch")
        return result("The requested snapshot does not match the target data.")

    required = ["latitude", "longitude", "accommodates"]
    if any(not valid_number(target.get(c)) for c in required):
        flags.append("missing_target_attributes")
        return result("The target lacks attributes needed to find comparables.")

    if (
        not -90 <= float(target["latitude"]) <= 90
        or not -180 <= float(target["longitude"]) <= 180
        or float(target["accommodates"]) <= 0
        or pd.isna(target.get("room_type"))
        or pd.isna(target.get("price_definition"))
    ):
        flags.append("invalid_target_attributes")
        return result("The target has invalid or missing comparison attributes.")

    candidates = listings[
        (listings["id"] != target["id"])
        & (listings["snapshot_id"].astype(str) == str(snapshot))
    ].copy()

    if candidates["id"].duplicated().any():
        flags.append("duplicate_listing_ids")
        return result("Duplicate listing IDs must be resolved before comparison.")

    for column in required:
        candidates[column] = pd.to_numeric(
            candidates[column], errors="coerce"
        )

    candidates = candidates[
        candidates["latitude"].between(-90, 90)
        & candidates["longitude"].between(-180, 180)
        & (candidates["accommodates"] > 0)
        & (
            (candidates["accommodates"] - float(target["accommodates"])).abs()
            <= settings["max_capacity_difference"]
        )
    ].copy()

    if settings["same_room_type"]:
        candidates = candidates[
            candidates["room_type"] == target["room_type"]
        ].copy()

    candidates["distance_km"] = [
        distance_km(
            float(target["latitude"]),
            float(target["longitude"]),
            lat,
            lon,
        )
        for lat, lon in zip(candidates["latitude"], candidates["longitude"])
    ]
    nearby = candidates[
        candidates["distance_km"] <= settings["max_distance_km"]
    ].copy()

    def add(claim, label, value, unit, rows, column, calculation):
        ids = [int(x) for x in rows["id"].tolist()]
        evidence.append(
            make_evidence(
                claim, label, value, unit, "observed",
                make_source(
                    snapshot, "listings", column, ids, calculation
                ),
            )
        )

    # An empty ID list is rejected by the current checker.
    if nearby.empty:
        flags.append("no_nearby_comparables")
        return result("No nearby listings meet the configured comparison criteria.")

    add(
        "market.nearby_count",
        "Nearby listings meeting location, room and capacity criteria",
        int(len(nearby)), "listings", nearby, "id", "count",
    )

    nearby["price_per_night"] = pd.to_numeric(
        nearby["price_per_night"], errors="coerce"
    )
    priced = nearby[
        (nearby["stay_type"] == "short")
        & (nearby["price_definition"] == target["price_definition"])
        & nearby["price_per_night"].map(valid_number)
        & (nearby["price_per_night"] > 0)
    ].copy()

    comps = priced.sort_values(
        ["distance_km", "id"], kind="stable"
    ).head(settings["max_comparables"])

    if comps.empty:
        flags.append("no_comparable_short_stay_prices")
        return result(
            "Nearby listings were found, but comparable short-stay prices "
            "are unavailable."
        )

    count = int(len(comps))
    add(
        "market.comparable_count", "Priced comparables selected",
        count, "listings", comps, "id", "count",
    )

    prices = comps["price_per_night"]
    statistics = {
        "median": float(prices.median()),
        "mean": float(prices.mean()),
        "min": float(prices.min()),
        "max": float(prices.max()),
    }
    for calculation, value in statistics.items():
        add(
            f"market.{calculation}_price",
            f"{calculation.title()} comparable asking price",
            value, "USD per night", comps,
            "price_per_night", calculation,
        )

    # Individual prices and source IDs let reviewers inspect every comparable.
    for _, row in comps.iterrows():
        add(
            f"market.comp_{int(row['id'])}_price",
            "Selected comparable asking price",
            float(row["price_per_night"]),
            "USD per night",
            comps[comps["id"] == row["id"]],
            "price_per_night",
            "value",
        )

    if count < settings["min_comparables"]:
        flags.append("few_comparables")

    median = statistics["median"]
    message = (
        f"Selected {count} priced comparables. "
        f"The median asking price is ${median:.2f} per night; "
        f"the observed range is ${statistics['min']:.2f}"
        f"–${statistics['max']:.2f}."
    )

    target_price = target.get("price_per_night")
    if (
        target["stay_type"] == "short"
        and valid_number(target_price)
        and float(target_price) > 0
    ):
        target_price = float(target_price)
        add(
            "market.target_price", "Target asking price",
            target_price, "USD per night", target_rows,
            "price_per_night", "value",
        )
        position = (
            "above" if target_price > median
            else "below" if target_price < median
            else "equal to"
        )
        message += (
            f" The target asking price of ${target_price:.2f} "
            f"is {position} the comparable median."
        )
    else:
        flags.append("target_has_no_valid_short_stay_price")
        message += " The target has no valid short-stay price for comparison."

    message += (
        " This is a market benchmark, not a date-specific price recommendation."
    )
    uncertainty = "high" if flags else "medium"
    return result(message, uncertainty)