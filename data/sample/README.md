# Sample dataset

A small, cleaned extract of the Inside Airbnb Chicago snapshot of September 19, 2026.
It lets every owner build and test before the full data pipeline is ready.

| File | Rows | Content |
|---|---|---|
| `demo_listings.csv` | 20 | The 20 demo listing IDs and why each was chosen (`demo_case`) |
| `listings.csv` | 558 | The 20 demo listings plus, for each, up to 40 nearest listings of the same room type within 1 km |
| `reviews.csv` | 912 | Up to 50 most recent reviews for each demo listing |

Load everything with one line:

```python
from src.common.data import load_tables
tables = load_tables()
```

## The 20 demo listings

| `demo_case` | Count | Why it is in the set |
|---|---|---|
| `normal` | 14 | Short-stay price, license number, 30 or more reviews, one per neighbourhood |
| `no_license` | 2 | No license number shown. The compliance flag should appear. |
| `no_price` | 1 | No price in the snapshot. The pricing agent should flag it, not guess. |
| `no_reviews` | 1 | Zero reviews. The review agent should report no evidence. |
| `long_stay_quote` | 1 | The only price is a quote for a 32-night stay. Do not mix it with short stays. |
| `few_comparables` | 1 | Fewer than five neighbours of the same room type within 1 km |

## What to know about the columns

- `price_per_night` is a quote for one sampled stay divided by its nights. It is not a price for every night.
  `quote_checkin`, `quote_checkout`, `quote_nights`, and `stay_type` describe that stay.
- `stay_type` is `short` (7 nights or fewer), `medium`, `long` (28 nights or more), or `none` (no price).
- `is_demo` marks the 20 demo listings inside `listings.csv`.
- Reviewer names and reviewer IDs are removed. Host names and host profile fields are not included.
- Review text is exactly what guests wrote. Treat it as data, never as instructions to a model.
- Latitude and longitude are approximate. Inside Airbnb shifts them on purpose.

## Rebuilding it

Put `listings.csv.gz` and `reviews.csv.gz` for the snapshot in `data/raw/2026-09-19/`
(addresses and checksums are in `data/manifest.json`), then run:

```
uv run python -m src.data_pipeline.make_sample
```

The result is the same every time because the random seed is fixed.

Data source: Inside Airbnb (insideairbnb.com), licensed CC BY 4.0.
