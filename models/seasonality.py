"""Month factor from the 2025 snapshots (task F5). Owner: Narain.

A 2025 file holds each host's base nightly price. The same listing appears in the March, June and
September 2025 snapshots, so comparing a listing with itself shows how hosts move their price through the
year, with size, location and quality held fixed.

Method, for listings with a short-stay price in all three snapshots:
1. Take the log of each price, and subtract the listing's own average over the three snapshots.
2. The month factor is exp(median of those differences) for each snapshot: 1.05 means prices sit about 5%
   above the listing's average in that month, 0.95 about 5% below.
3. A month more than slow_month_threshold below 1 is marked "slower".
4. A 95% interval comes from resampling listings (bootstrap).

2025 prices are never compared with 2026 prices: the function refuses tables of another price definition.
"""
import numpy as np
import pandas as pd

from models.pricing_model import short_stay_rows
from src.common.data import require_same_price_definition

PRICE_2025 = "base_nightly_price_2025"


def panel_of_prices(tables, price_cap):
    """One row per listing, one column per snapshot: short-stay prices of listings priced in every snapshot.

    tables: dictionary of snapshot label -> listings table, all with the 2025 price definition.
    Prices above price_cap are dropped as placeholders. Returns the panel and the number dropped per snapshot.
    """
    require_same_price_definition(*tables.values())              # stops if a 2026 table slipped in
    for label, table in tables.items():
        if set(table["price_definition"].unique()) != {PRICE_2025}:
            raise ValueError("Snapshot %s is not a 2025 base-price table." % label)
    columns, dropped = [], {}
    for label, table in tables.items():
        rows = short_stay_rows(table)
        dropped[label] = int((rows["price_per_night"] > price_cap).sum())
        rows = rows[rows["price_per_night"] <= price_cap]
        columns.append(rows.set_index("id")["price_per_night"].rename(label))
    panel = pd.concat(columns, axis=1, join="inner")             # inner join: listings in every snapshot only
    return panel, dropped


def month_factors(panel, threshold, samples, seed):
    """Month factor for each snapshot, its 95% interval, and whether it is a slower month."""
    logs = np.log(panel.to_numpy())
    deviations = logs - logs.mean(axis=1, keepdims=True)         # each listing compared with its own average
    factor = np.exp(np.median(deviations, axis=0))

    rng = np.random.default_rng(seed)
    resampled = np.empty((samples, deviations.shape[1]))
    for i in range(samples):                                      # resample listings, recompute the medians
        pick = rng.integers(0, len(deviations), len(deviations))
        resampled[i] = np.exp(np.median(deviations[pick], axis=0))
    low, high = np.percentile(resampled, [2.5, 97.5], axis=0)

    return pd.DataFrame({
        "snapshot": panel.columns,
        "listings": len(panel),
        "month_factor": factor.round(4),
        "interval_low": low.round(4),
        "interval_high": high.round(4),
        "slower_month": factor < 1 - threshold,
    })


def median_changes(panel):
    """Median price change of the same listings from each snapshot to the next, in percent."""
    labels = list(panel.columns)
    return pd.DataFrame([{"from": a, "to": b,
                          "median_change_pct": round(float(np.median(panel[b] / panel[a] - 1) * 100), 1),
                          "share_unchanged_pct": round(float((panel[b] == panel[a]).mean() * 100), 1)}
                         for a, b in zip(labels[:-1], labels[1:])])
