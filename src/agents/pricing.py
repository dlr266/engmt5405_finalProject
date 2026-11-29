"""Dynamic Pricing agent. Owner: Narain.

Suggests a short-stay nightly price range for one listing and compares it with the listing's current quote.

- Python computes every number. No LLM call is needed: the recommendation is written from the evidence.
- The model (models/pricing_model.py) predicts log price from listing attributes. The range comes from
  out-of-fold errors, so it reflects how wrong the model usually is.
- Only short-stay prices are used (docs/contracts.md, section 7). A medium or long-stay quote, or no
  price at all, gives a flag. The agent never invents a current price.
- Tunable values are in the [pricing] section of config/decisions.toml.
"""
import math
from functools import lru_cache

import numpy as np
import pandas as pd

from models.pricing_model import (fit_price_model, group_members, predict_prices, price_range,
                                  short_stay_rows, trim_outliers, weekday_weekend_prices)
from src.common.config import load_settings
from src.common.contracts import make_evidence, make_result, make_source
from src.common.data import default_source, get_listing, load_tables

AGENT = "pricing"


@lru_cache(maxsize=4)
def trained_model(source, snapshot_id):
    """Fit the model once per data source and snapshot, then reuse it for every listing in the run."""
    settings = load_settings()["pricing"]
    listings = load_tables(source)["listings"]
    listings = listings[listings["snapshot_id"] == snapshot_id]
    train, cutoffs = trim_outliers(short_stay_rows(listings), settings["outlier_low_percentile"],
                                   settings["outlier_high_percentile"])
    if len(train) < settings["min_training_rows"]:   # too few prices to fit a model
        return train, cutoffs, None
    return train, cutoffs, fit_price_model(train, settings)


def no_advice(message, flag):
    """A valid result with no numbers, for cases where giving a price would be a guess."""
    return make_result(AGENT, message, [], ["No price advice was given, so nothing was assumed."], "high", [flag])


def is_number(value):
    """True for a real number (not None, not missing)."""
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def run(state):
    """Take the shared state and return one agent result."""
    settings = load_settings()["pricing"]
    snapshot = state["snapshot_id"]

    # The graph puts the listing in the state. If it is missing (for example in a test), look it up.
    listing = state.get("listing") or get_listing(load_tables(), state["listing_id"])
    if listing is None:
        return no_advice("No price advice: listing %s is not in the data." % state["listing_id"], "listing_not_found")

    train, (cut_low, cut_high), model = trained_model(default_source(), snapshot)
    if model is None:
        return no_advice("No price advice: too few short-stay prices in snapshot %s to fit the model." % snapshot,
                         "too_little_training_data")

    listing_id = int(listing["id"])
    stay_type = listing.get("stay_type")
    current = listing.get("price_per_night")
    has_short_price = stay_type == "short" and is_number(current) and current > 0
    flags = []

    if not has_short_price and not settings["predict_when_no_price"]:
        return no_advice("No price advice: this listing has no short-stay price in the snapshot.", "no_price")

    # Model estimate and range, rounded to whole dollars (the text shows the same numbers).
    estimate = float(predict_prices(model, pd.DataFrame([listing]))[0])
    low, high = (float(v[0]) for v in price_range(model, np.array([estimate])))
    weekday, weekend = (float(v) for v in weekday_weekend_prices(model, estimate))
    estimate, low, high, weekday, weekend = round(estimate), round(low), round(high), round(weekday), round(weekend)

    method = "%s regression on log price, trained on %d short-stay listings of snapshot %s" % (
        model["model_type"], model["n_train"], snapshot)
    range_note = "estimate x exp(%d%% quantile of out-of-fold log errors)"
    evidence = [
        make_evidence("pricing.estimate", "Model estimate of a short-stay price per night", estimate,
                      "USD per night", "modeled",
                      make_source(snapshot, "listings", "price_per_night", [listing_id], method)),
        make_evidence("pricing.range_low", "Low end of the suggested price range", low, "USD per night", "modeled",
                      make_source(snapshot, "listings", "price_per_night", [listing_id],
                                  range_note % (settings["range_low_quantile"] * 100))),
        make_evidence("pricing.range_high", "High end of the suggested price range", high, "USD per night", "modeled",
                      make_source(snapshot, "listings", "price_per_night", [listing_id],
                                  range_note % (settings["range_high_quantile"] * 100))),
    ]

    # Weekday and weekend nights: the estimate moved by the weekend effect (models/pricing_model.py, task 5.2).
    effect = "estimate x exp(weekend slope %.3f x (%s - mean weekend share %.2f)); slope fitted on %d quoted stays"
    evidence += [
        make_evidence("pricing.weekday_estimate", "Model estimate for a weekday night (Sunday to Thursday)", weekday,
                      "USD per night", "modeled",
                      make_source(snapshot, "listings", "price_per_night", [listing_id],
                                  effect % (model["weekend_slope"], "0", model["weekend_mean_share"], model["weekend_n"]))),
        make_evidence("pricing.weekend_estimate", "Model estimate for a weekend night (%s)" % " and ".join(settings["weekend_nights"]),
                      weekend, "USD per night", "modeled",
                      make_source(snapshot, "listings", "price_per_night", [listing_id],
                                  effect % (model["weekend_slope"], "1", model["weekend_mean_share"], model["weekend_n"]))),
    ]
    nights_text = " Expect about $%d on weekday nights and $%d on %s nights." % (
        weekday, weekend, " and ".join(settings["weekend_nights"]))

    # Neighbourhood baseline: median of the training listings in the same neighbourhood and room type.
    members = group_members(train, listing["neighbourhood"], listing["room_type"])
    neighbourhood_text = ""
    if len(members) >= settings["min_group_size"]:
        median = round(float(train[train["id"].isin(members)]["price_per_night"].median()))
        evidence.append(make_evidence(
            "pricing.neighbourhood_median", "Median short-stay price, same neighbourhood and room type", median,
            "USD per night", "observed", make_source(snapshot, "listings", "price_per_night", members, "median")))
        neighbourhood_text = " Listings of the same room type in %s have a median of $%d." % (
            listing["neighbourhood"], median)
    else:
        flags.append("thin_neighbourhood_group: fewer than %d short-stay prices for this neighbourhood and room type"
                     % settings["min_group_size"])

    # Compare with the current quote, only when it is a short-stay price.
    range_text = "a typical short-stay price for a listing like this is $%d to $%d per night (model estimate $%d)." % (
        low, high, estimate)
    if has_short_price:
        current = round(float(current))
        evidence.append(make_evidence(
            "pricing.current_price", "Current short-stay quote per night", current, "USD per night", "observed",
            make_source(snapshot, "listings", "price_per_night", [listing_id], "value")))
        if current > high:
            advice = "Your current quote of $%d is above that range. If bookings are slow, consider moving toward $%d." % (current, high)
        elif current < low:
            advice = "Your current quote of $%d is below that range. You may have room to raise it toward $%d." % (current, low)
        else:
            advice = "Your current quote of $%d is inside that range, in line with similar listings." % current
        if current < cut_low or current > cut_high:
            flags.append("current_price_extreme: outside the 1st to 99th percentile of short-stay prices")
        recommendation = "Based on its attributes, " + range_text + nights_text + " " + advice + neighbourhood_text
    elif stay_type in ("medium", "long"):
        flags.append("not_short_stay_quote: the only price is for a %s stay and is not compared" % stay_type)
        recommendation = ("The only price in the snapshot is a quote for a %s stay, which is not comparable with short "
                          "stays. As a starting point, %s%s%s" % (stay_type, range_text, nights_text, neighbourhood_text))
    else:
        flags.append("no_price: no price in the snapshot; the range is modeled only")
        recommendation = ("This listing has no price in the snapshot, so it cannot be compared. As a starting point, "
                          "%s%s%s" % (range_text, nights_text, neighbourhood_text))

    narrow = (high - low) / estimate < settings["narrow_range_ratio"]
    uncertainty = "high" if (not has_short_price or not neighbourhood_text) else ("low" if narrow and not flags else "medium")

    assumptions = [
        "Prices are 2026 quotes for one sampled stay divided by its nights. Only short stays (7 nights or fewer) are used.",
        "The range is meant to cover about %d%% of similar listings, based on the model's out-of-fold errors."
        % round((settings["range_high_quantile"] - settings["range_low_quantile"]) * 100),
        "Prices outside the %d-%d percentile range were left out of training."
        % (settings["outlier_low_percentile"], settings["outlier_high_percentile"]),
        "The model was trained on this snapshot's listings, which can include this one.",
        "Weekday and weekend prices use one Chicago-wide weekend effect, estimated from quoted stays that start on "
        "different days. It is the same for every listing.",
        "The weekend effect comes from summer and early-fall stays booked a few days ahead. A hand check of December "
        "prices found a much smaller weekend premium, so the weekend price may be too high for other periods.",
        "No seasonal or holiday adjustment is applied.",
    ]
    return make_result(AGENT, recommendation, evidence, assumptions, uncertainty, flags)
