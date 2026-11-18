# Interface contract

This file is the agreement between the six modules. Code against it, not against another person's code.
The same shapes are in `src/common/contracts.py` and `src/common/state.py`. Use the helper functions there.

**To change this contract:** message the whole team first, then open a pull request that updates this file,
`src/common/contracts.py`, and the tests together.

## 1. The rule for every agent

Every agent is one function in its own file:

```python
def run(state):
    ...
    return result
```

- It reads from the shared state. It does not change the state itself.
- It returns one dictionary. The graph stores that dictionary under the agent's key.
- Python computes every number. The LLM only explains or classifies.
- Missing or odd data produces a flag, never a guess.

## 2. Shared state

One plain dictionary passes through the workflow. Start one with `new_state(listing_id)`.

| Key | Written by | Content |
|---|---|---|
| `snapshot_id` | run input | Data snapshot, for example `"2026-09-19"` |
| `listing_id` | run input | The listing under review |
| `investment_inputs` | run input | Property price and financing terms typed by the user |
| `listing` | data loader | Cleaned attributes for that listing (one row as a dictionary) |
| `market` | market agent | One agent result |
| `pricing` | pricing agent | One agent result |
| `reviews` | review agent | One agent result |
| `investment` | investment and compliance agent | One agent result |
| `checker` | checker | One checker result |
| `strategy` | strategy agent | One combined plan |
| `human_approved` | dashboard | `True` or `False` |
| `errors` | any step | List of error messages |

## 3. Agent result

Returned by the market, pricing, review, and investment agents. Build it with `make_result(...)`.

| Field | Type | Meaning |
|---|---|---|
| `agent` | text | `"market"`, `"pricing"`, `"reviews"`, or `"investment"` |
| `recommendation` | text | Plain-language advice for the host |
| `evidence` | list | Evidence items (section 4). Every number in the recommendation must be here. |
| `assumptions` | list of text | What the agent assumed, in plain sentences |
| `uncertainty` | text | `"low"`, `"medium"`, or `"high"` |
| `flags` | list of text | Problems a person should look at. Empty if none. |

## 4. Evidence item

One number or short fact, with its source. Build it with `make_evidence(...)` and `make_source(...)`.

| Field | Type | Meaning |
|---|---|---|
| `claim_id` | text | Short unique name, for example `"market.median_price"` |
| `label` | text | Words a host can read |
| `value` | number or text | The value, computed in Python |
| `unit` | text | For example `"USD per night"` or `"listings"` |
| `kind` | text | `"observed"` (read from data), `"modeled"` (predicted), or `"assumed"` (an input we chose) |
| `source` | dictionary | Where it came from (below) |

The `source` dictionary:

| Field | Meaning |
|---|---|
| `snapshot_id` | Which data snapshot |
| `table` | Which table, for example `"listings"` |
| `column` | Which column, for example `"price_per_night"` |
| `listing_ids` | The listing IDs that were used |
| `calculation` | What was done, for example `"median"` |

Example:

```python
from src.common.contracts import make_evidence, make_result, make_source

source = make_source("2026-09-19", "listings", "price_per_night", [101, 102, 103], "median")
item = make_evidence("market.median_price", "Median price of comparable listings", 192.0,
                     "USD per night", "observed", source)
result = make_result("market", "Your price is above the median of nearby listings.",
                     [item], ["Comparable means same room type within 1 km."], "low", [])
```

## 5. Checker result

Build it with `make_checker_result(...)`.

| Field | Type | Meaning |
|---|---|---|
| `status` | text | `"PASS"`, `"FLAG"`, or `"FAIL"` |
| `invalid_sources` | list of text | Claim IDs whose source could not be verified |
| `held_items` | list of text | Claim IDs kept out of the final plan |
| `trace` | list of text | One line for each check that was run |

- **PASS:** every number was recomputed and matched.
- **FLAG:** the numbers are valid, but something needs a person's attention.
- **FAIL:** a number, a source, or a listing ID is wrong. The strategy agent does not use that result.

## 6. Strategy result

| Field | Type | Meaning |
|---|---|---|
| `plan` | list of text | The combined actions, in priority order |
| `conflict_rule` | text | The rule used when agents disagreed. Empty if none. |
| `used_agents` | list of text | The agents whose results were used |

## 7. Prices

Prices from different definitions are never compared or mixed.

- In the 2026 snapshots, the price is a quote for one sampled stay, divided by nights.
- Each listing row carries `price_definition`, `quote_checkin`, `quote_checkout`, `quote_nights`, and `stay_type`.
- `stay_type` is `"short"` (7 nights or fewer), `"medium"`, `"long"` (28 nights or more), or `"none"` (no price).

## 8. How to check your module

```python
from src.common.contracts import find_result_problems

problems = find_result_problems(result)   # an empty list means the result is valid
```

The test suite runs this check on every agent.
