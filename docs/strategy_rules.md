# How the combined plan is made

The strategy agent (`src/graph/strategy.py`) makes no LLM call and computes no new number. It applies three written rules:

1. **Checker rule.** A result the checker held is not used.
2. **Price conflict rule.** The market and pricing evidence are each compared with the listing's own price.
   Market points higher when the median of the comparable listings is more than 5% above the listing's price,
   and lower when it is more than 5% below. Pricing points higher when the listing's price is below the whole
   suggested range, and lower when it is above the whole range. A price inside the range means "keep it".
   If one agent points higher and the other lower, only the agent with the lower uncertainty is followed.
   On a tie, market is followed, because its number is observed and the pricing range is modeled.
   The rule that was used is written into `strategy["conflict_rule"]`.
3. **Order rule.** The advice that is left is listed in the order set in the settings file.

For the price check to run, the two agents must use these claim IDs for one evidence item each:

| Agent | Claim ID | Value |
|---|---|---|
| Market | `market.median_price` | Median price of the comparable listings, USD per night |
| Pricing | `pricing.range_low` | Low end of the suggested price range, USD per night |
| Pricing | `pricing.range_high` | High end of the suggested price range, USD per night |

If an item is missing, or the listing has no short-stay price, nothing is set aside and
`conflict_rule` says why, starting with `Not checked:`. The order, the claim IDs, the 5% band, and the
tie winner are in the `[strategy]` section of `config/decisions.toml`.

## How often the conflict rule fires

It is rare. On the full data the price check can be made for 5,275 of the 8,695 listings, and 10 of them
(0.2%) are a conflict. No demo listing has one. The counts and the ten listings are in
[`strategy_conflict_count.md`](strategy_conflict_count.md). To make the file again, build the full data and run
`uv run python -m src.graph.conflict_count --data curated`. It takes about 10 minutes.

The shape of the strategy result is in [`contracts.md`](contracts.md), section 6.
