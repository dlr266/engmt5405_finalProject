# How often the price conflict rule fires

Written by `uv run python -m src.graph.conflict_count --data curated`. Do not edit by hand.

Data: `curated`, snapshot 2026-09-19. The rule is rule 2 in [`strategy_rules.md`](strategy_rules.md).

For each listing the market agent and the pricing agent were run, and the strategy agent's own price
check was asked what it would do. The checker was not run, so the count assumes it held neither result.

| What happened | Listings |
|---|---|
| All listings in the data | 8,695 |
| Price check made | 5,275 |
| Conflict: one agent points higher and the other lower | 10 (0.2% of the checks made) |
| Not checked: this listing's price is not a short-stay quote. | 2,075 |
| Not checked: this listing has no price to compare with. | 1,244 |
| Not checked: the market result has no number with the claim ID 'market.median_price'. | 101 |

## The conflicts

| Listing ID | What the strategy agent wrote |
|---|---|
| 4365466 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (high uncertainty). |
| 23122592 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (high uncertainty). |
| 23123158 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (high uncertainty). |
| 54391093 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (medium uncertainty). |
| 620916541701563155 | The market evidence points to a higher price and the pricing evidence points to a lower price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (medium uncertainty). |
| 623822324539298070 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (medium uncertainty). |
| 856467809893977646 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: pricing (medium uncertainty). Set aside: market (high uncertainty). |
| 1120668272475101075 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (high uncertainty). Set aside: pricing (high uncertainty). |
| 1335645946146071326 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (medium uncertainty). |
| 1609865079293018261 | The market evidence points to a lower price and the pricing evidence points to a higher price. Rule: follow the agent with the lower uncertainty. On a tie, follow market. Followed: market (medium uncertainty). Set aside: pricing (medium uncertainty). |

Limits: the pricing range comes from a fitted model, so a listing whose price sits right at the edge
of its range can change sides on another computer. The count describes one snapshot.
