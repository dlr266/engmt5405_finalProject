"""Pricing model: features, baselines, the regression, price ranges, and error measures. Owner: Narain.

Used by the pricing agent (src/agents/pricing.py) and by the backtest (models/backtest.py).
Python computes every number here. No LLM is involved.

The target is price_per_night for short stays only. In the 2026 snapshots that price is a quote for one
sampled stay divided by its nights (docs/contracts.md, section 7), so medium and long stays are left out.
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Listing columns the model uses. bathrooms and instant_bookable are left out: they are empty in the source.
NUMERIC_FEATURES = [
    "latitude", "longitude", "accommodates", "bedrooms", "beds", "minimum_nights",
    "availability_30", "availability_90", "availability_365",
    "number_of_reviews", "number_of_reviews_ltm",
    "review_scores_rating", "review_scores_cleanliness", "review_scores_location", "review_scores_value",
    "is_superhost", "has_license",
]
CATEGORY_FEATURES = ["neighbourhood", "room_type", "property_type"]
FEATURES = NUMERIC_FEATURES + CATEGORY_FEATURES


# ---------------------------------------------------------------- data preparation

def add_derived_columns(listings):
    """Return a copy with the two yes/no columns the model needs, written as 1 or 0."""
    df = listings.copy()
    df["is_superhost"] = (df["host_is_superhost"] == "t").astype(float)
    # A license counts when the text is present and not blank.
    license_text = df["license"].astype(object)   # object type so blank and missing can both be checked
    df["has_license"] = (license_text.notna() & license_text.astype(str).str.strip().ne("")).astype(float)
    return df


def short_stay_rows(listings):
    """Rows with a usable short-stay price: stay_type is "short" and the price is above zero."""
    price = pd.to_numeric(listings["price_per_night"], errors="coerce")
    keep = (listings["stay_type"] == "short") & price.notna() & (price > 0)
    return add_derived_columns(listings[keep])


def trim_outliers(rows, low_percentile, high_percentile):
    """Drop prices outside the given percentiles. Returns the kept rows and the two cut-off prices."""
    low = float(np.percentile(rows["price_per_night"], low_percentile))
    high = float(np.percentile(rows["price_per_night"], high_percentile))
    kept = rows[(rows["price_per_night"] >= low) & (rows["price_per_night"] <= high)]
    return kept, (low, high)


# ---------------------------------------------------------------- the model

def build_pipeline(model_type, ridge_alpha, min_category_count):
    """Feature preparation plus the regression, as one scikit-learn pipeline."""
    numeric = Pipeline([
        ("fill", SimpleImputer(strategy="median", add_indicator=True)),  # missing -> median, plus a "was missing" column
        ("scale", StandardScaler()),
    ])
    categories = Pipeline([
        ("fill", SimpleImputer(strategy="constant", fill_value="missing")),
        # Rare categories (fewer than min_category_count rows) are grouped together; unseen ones are ignored.
        ("encode", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=min_category_count,
                                 sparse_output=False)),
    ])
    prepare = ColumnTransformer([("num", numeric, NUMERIC_FEATURES), ("cat", categories, CATEGORY_FEATURES)])

    if model_type == "ridge":
        regressor = Ridge(alpha=ridge_alpha)
    elif model_type == "gradient_boosting":
        regressor = HistGradientBoostingRegressor(random_state=0)
    else:
        raise ValueError("model_type must be 'ridge' or 'gradient_boosting', not %r" % model_type)
    return Pipeline([("prepare", prepare), ("model", regressor)])


def fit_price_model(train, settings, model_type=None):
    """Fit the model on log price and measure how wide a price range should be.

    settings is the [pricing] section of config/decisions.toml.
    The range comes from out-of-fold errors (5-fold cross-validation), so it is not too narrow.
    """
    model_type = model_type or settings["model_type"]
    pipeline = build_pipeline(model_type, settings["ridge_alpha"], settings["min_category_count"])
    log_price = np.log(train["price_per_night"].to_numpy())  # log price: errors become percentages

    folds = min(5, len(train))
    out_of_fold = cross_val_predict(pipeline, train[FEATURES], log_price, cv=folds)
    residuals = log_price - out_of_fold
    pipeline.fit(train[FEATURES], log_price)

    model = {
        "pipeline": pipeline,
        "model_type": model_type,
        "n_train": int(len(train)),
        "train_ids": train["id"].tolist(),
        "residual_low": float(np.quantile(residuals, settings["range_low_quantile"])),
        "residual_high": float(np.quantile(residuals, settings["range_high_quantile"])),
    }
    # Weekend effect: how the out-of-fold error moves with the share of weekend nights in the quoted stay.
    shares = weekend_share(train, settings["weekend_nights"])
    model.update(fit_weekend_effect(residuals, shares))
    return model


def predict_prices(model, rows):
    """Predicted price per night in dollars for each row."""
    rows = add_derived_columns(rows) if "has_license" not in rows else rows
    return np.exp(model["pipeline"].predict(rows[FEATURES]))


def price_range(model, predicted):
    """Low and high end of the range around a predicted price (same shape as predicted)."""
    return predicted * np.exp(model["residual_low"]), predicted * np.exp(model["residual_high"])


# ---------------------------------------------------------------- weekend adjustment (task 5.2)
#
# The public data has no price for each night. Each 2026 price is the average over one quoted stay, and those
# stays start on different days. A stay of Fri+Sat nights is all weekend; a Mon+Tue stay has no weekend night.
# So: fit the model without any day information, then ask how its error changes with the weekend share of the
# quoted stay. The slope (in log price) is the weekend effect.

def weekend_share(rows, weekend_nights):
    """Share of the quoted stay's nights that fall on weekend nights (0 to 1). Missing when the quote is missing."""
    shares = []
    for checkin, nights in zip(rows["quote_checkin"], rows["quote_nights"]):
        if pd.isna(checkin) or pd.isna(nights) or nights <= 0:
            shares.append(np.nan)
            continue
        dates = pd.date_range(pd.Timestamp(checkin), periods=int(nights))   # one date per night slept
        shares.append(float(np.mean([day.day_name() in weekend_nights for day in dates])))
    return np.array(shares)


def fit_weekend_effect(residuals, shares):
    """Straight-line fit of log-price error on weekend share. Returns the slope, its standard error, and the mean share.

    weekend_slope = 0.10 means an all-weekend stay is priced about exp(0.10) - 1 = 10.5% above an all-weekday one.
    """
    keep = ~np.isnan(shares)
    x, y = shares[keep], np.asarray(residuals)[keep]
    if len(x) < 3 or np.var(x) == 0:
        return {"weekend_slope": 0.0, "weekend_slope_se": float("nan"), "weekend_mean_share": 0.0, "weekend_n": int(len(x))}
    slope, intercept = np.polyfit(x, y, 1)                      # ordinary least squares, one predictor
    spread = y - (intercept + slope * x)
    se = np.sqrt(np.sum(spread ** 2) / (len(x) - 2) / np.sum((x - x.mean()) ** 2))   # standard error of the slope
    return {"weekend_slope": float(slope), "weekend_slope_se": float(se),
            "weekend_mean_share": float(x.mean()), "weekend_n": int(len(x))}


def weekday_weekend_prices(model, estimate):
    """Turn a model estimate (for the typical mix of nights) into a weekday-night and a weekend-night price."""
    slope, mean_share = model["weekend_slope"], model["weekend_mean_share"]
    weekday = estimate * np.exp(slope * (0.0 - mean_share))     # a stay with no weekend nights
    weekend = estimate * np.exp(slope * (1.0 - mean_share))     # a stay of only weekend nights
    return weekday, weekend


def adjust_for_stay(model, estimate, shares):
    """Adjust estimates to the weekend share of a particular quoted stay (used to test the adjustment)."""
    shares = np.where(np.isnan(shares), model["weekend_mean_share"], shares)   # unknown share -> no adjustment
    return estimate * np.exp(model["weekend_slope"] * (shares - model["weekend_mean_share"]))


# ---------------------------------------------------------------- baselines

def group_baseline(train, rows, min_group_size):
    """Median training price for the same neighbourhood and room type.

    If that group has fewer than min_group_size listings, fall back to the room-type median, then the
    overall median. Returns (prices, basis) where basis says which median was used for each row.
    """
    by_group = train.groupby(["neighbourhood", "room_type"])["price_per_night"].agg(["median", "count"])
    by_room = train.groupby("room_type")["price_per_night"].agg(["median", "count"])
    overall = float(train["price_per_night"].median())

    prices, basis = [], []
    for neighbourhood, room_type in zip(rows["neighbourhood"], rows["room_type"]):
        key = (neighbourhood, room_type)
        if key in by_group.index and by_group.loc[key, "count"] >= min_group_size:
            prices.append(float(by_group.loc[key, "median"]))
            basis.append("neighbourhood and room type")
        elif room_type in by_room.index and by_room.loc[room_type, "count"] >= min_group_size:
            prices.append(float(by_room.loc[room_type, "median"]))
            basis.append("room type only")
        else:
            prices.append(overall)
            basis.append("all listings")
    return np.array(prices), basis


def group_members(train, neighbourhood, room_type):
    """IDs of the training listings in one neighbourhood and room type (for evidence sources)."""
    same = train[(train["neighbourhood"] == neighbourhood) & (train["room_type"] == room_type)]
    return same["id"].tolist()


def distance_km(lat, lon, lats, lons):
    """Distance in km from one point to many points (haversine formula)."""
    lat, lon, lats, lons = map(np.radians, [lat, lon, np.asarray(lats, float), np.asarray(lons, float)])
    a = np.sin((lats - lat) / 2) ** 2 + np.cos(lat) * np.cos(lats) * np.sin((lons - lon) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def comparable_median(train, row, market_settings):
    """Median price of comparable listings, using the market agent's limits from config/decisions.toml.

    Comparable: same room type, within max_distance_km, capacity within max_capacity_difference,
    not the listing itself. Keeps the nearest max_comparables. Returns (median or None, listing IDs).
    None means fewer than min_comparables were found.
    """
    pool = train[(train["room_type"] == row["room_type"]) & (train["id"] != row["id"])]
    if market_settings["max_capacity_difference"] is not None:
        pool = pool[(pool["accommodates"] - row["accommodates"]).abs() <= market_settings["max_capacity_difference"]]
    km = distance_km(row["latitude"], row["longitude"], pool["latitude"], pool["longitude"])
    pool = pool.assign(km=km)
    pool = pool[pool["km"] <= market_settings["max_distance_km"]].nsmallest(market_settings["max_comparables"], "km")
    if len(pool) < market_settings["min_comparables"]:
        return None, pool["id"].tolist()
    return float(pool["price_per_night"].median()), pool["id"].tolist()


# ---------------------------------------------------------------- error measures

def error_measures(actual, predicted):
    """MAE and RMSE in dollars per night, plus the median percentage error."""
    actual, predicted = np.asarray(actual, float), np.asarray(predicted, float)
    error = predicted - actual
    return {
        "n": int(len(actual)),
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error ** 2))),
        "median_abs_pct_error": float(np.median(np.abs(error) / actual) * 100),
    }
