# Hand-collected Airbnb prices (task 5.2)

`demo_prices.csv` holds one weekday and one weekend nightly price for each of the 20 demo listings,
read by hand from Airbnb. It checks the modeled weekday and weekend prices (`uv run python -m models.weekend`).

How each price was recorded:

- Open the listing's link in the row. The check-in and check-out dates are already in the link.
  Weekday stay: check-in Tuesday, December 8, 2026. Weekend stay: check-in Friday, December 11, 2026.
  Both are two nights, or the listing's minimum stay if that is longer.
- Open the price breakdown ("$X x 2 nights") and record X, the nightly rate before cleaning fees, service fees
  and taxes. If Airbnb shows only a total, record (total before fees and taxes) / nights.
- If the dates are not available or the listing no longer exists, leave the price empty and say why in `notes`.
- Fill `collected_on` with the date the prices were read.

A weekend stay with check-in on Friday covers Friday and Saturday nights, the weekend nights in `config/decisions.toml`.
A stay longer than two nights includes other nights too; `models/weekend.py` records the actual dates.
