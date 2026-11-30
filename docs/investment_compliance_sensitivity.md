# F3 — Registration and Restricted-Zone Review; Investment Sensitivity

**Owner:** Kezia Mally Puteri
**Issue:** #43
**Scope:** Informational decision support, not an address-level legal compliance determination or realized investment forecast.
**Source of model assumptions:** `src/agents/investment.py` and `[investment]` in `config/decisions.toml` (project repository snapshot); dashboard example uses an advertised short-stay nightly quote, not booking income.

## A. Chicago registration and restricted-zone rules

| Rule / consideration | Official source | What Airbnb360 does | What it cannot verify |
|---|---|---|---|
| **Shared housing registration.** A shared housing unit generally requires a City-approved registration before operating as a Chicago short-term rental (31 days or fewer); other rental categories may require a different applicable license. | [City of Chicago — Shared Housing Registrations](https://chicago.gov/sharedhousing); [Chicago Municipal Code § 4-13-230](https://codelibrary.amlegal.com/codes/chicago/latest/chicago_il/0-0-0-2611428) | Shows the license/registration identifier as listed, or raises `registration_not_shown` if no identifier appears. This output is **informational**. | It does not query the live City registry, check whether an identifier is active or belongs to the listing, or establish that the applicable license class is satisfied. |
| **Registration requirements and restrictions.** Chicago Municipal Code Chapter 4-14 describes registration and operating requirements applicable to shared housing. | [Chicago Municipal Code Chapter 4-14](https://codelibrary.amlegal.com/codes/chicago/latest/chicago_il/0-0-0-2611518); [City shared housing guidance](https://chicago.gov/sharedhousing) | Links to applicable City sources and advises manual review. This output is **informational**. | The agent does not check owner eligibility, dwelling conditions, specific building rules, tax remittance, or continuing compliance. |
| **Restricted Residential Zone precincts.** Chicago permits precinct-level restrictions on new or additional shared housing units and vacation rentals; effect and grandfathering depend on the applicable ordinance and circumstances. | [Office of City Clerk — Restricted Precincts](https://www.chicityclerk.com/houseshare/restricted-precincts); [City Clerk — House Share Guidelines](https://www.chicityclerk.com/house-share-guidelines); [Chicago restricted-zone dataset](https://data.cityofchicago.org/Buildings/House-Share-Restricted-Residential-Zone-Precincts/8eww-pamb) | Always raises `restricted_zone_not_verified` and directs the host to official precinct-level information. This output is **informational**. | Public listing coordinates are approximate; the model cannot confirm the exact street address, precinct, zoning or whether an exception applies. |

**Suggested action for a host:** verify the *actual property address*, the applicable rental type and registration/license with Chicago's responsible authorities; check the current restricted-precinct designation and any exceptions before making a purchase or operating decision. The agent must not label a property “legal” or “illegal” from the fields it has.

## B. Model formulas and assumptions

For occupancy scenario `s`, average monthly gross revenue is:

`Revenue_s = nightly_rate × (365/12) × occupancy_s`

Monthly operating expenses are:

`Expenses_s = 35% × Revenue_s + fixed_monthly_expenses`

Monthly cash flow is:

`CashFlow_s = Revenue_s − Expenses_s − mortgage_principal_and_interest_payment`

Mortgage payment uses standard fixed-rate amortization of `purchase_price × (1 − down_payment_percent/100)` over the user-entered term; no financing assumptions are inferred from the Airbnb listing.

The model's occupancy assumptions are **45% conservative**, **58% base**, and **70% optimistic**. The **35% variable operating expense** is a placeholder assumption from `config/decisions.toml`, not a market-validated cost estimate. Occupancy is not inferred from availability. Taxes, closing costs, appreciation, depreciation, tax benefits, insurance/HOA and maintenance not entered as fixed costs are outside this calculation. Negative monthly cash flow is not a valuation or ROI conclusion.

## C. One-at-a-time input sensitivity — cash flow per average month (USD)

**Baseline input example:** advertised short-stay quote **$129.50/night**, purchase **$300,000**, **20%** down, **6%** annual mortgage interest, **30** years, **$150** fixed monthly costs, **35%** variable expense rate. Values are rounded to two decimals; each variation changes only the named input, keeping the three occupancy scenarios fixed.

| Input case | Conservative 45% | Base 58% | Optimistic 70% |
|---|---:|---:|---:|
| Baseline | -$436.78 | -$103.93 | +$203.30 |
| Nightly quote **−10%** ($116.55) | -$551.99 | -$252.43 | +$24.08 |
| Nightly quote **+10%** ($142.45) | -$321.56 | +$44.56 | +$382.53 |
| Mortgage interest **7%** (rather than 6%) | -$594.58 | -$261.74 | +$45.50 |
| Down payment **30%** (rather than 20%) | -$256.91 | +$75.93 | +$383.17 |
| Fixed monthly costs **$250** (rather than $150) | -$536.78 | -$203.93 | +$103.30 |
| Purchase price **$320,000** (rather than $300,000) | -$532.70 | -$199.86 | +$107.38 |

**Interpretation.** At the baseline rate and financing assumptions, the conservative and base cases have negative monthly modeled cash flow; only the optimistic occupancy case is positive. A 10% higher asking quote moves the base case slightly positive, but a quote increase does **not** mean booked occupancy or actual revenue will rise. A larger down payment reduces monthly debt service but increases initial cash invested; this table does not compare total returns. Small changes to interest, costs, or purchase price can materially change the apparent investment case. No result is a guarantee of occupancy, rent collected or legality.

**Validation behavior.** Financing inputs that are missing, invalid, or include a loan term shorter than one month are flagged; the agent does not generate cash-flow scenarios using invalid financing inputs. Checker limitations and unverified registration/restricted-zone status are disclosed, rather than silently approved.

## D. Verification and limitations

The figures above reproduce the investment scenario formula in `src/agents/investment.py`; the baseline values correspond to the previously displayed example and are not an independent market forecast. Official Chicago links should be rechecked at decision time, because rules, zones and administrative records can change. The analysis is **informational** and must be reviewed by a human; it is not legal, financial, tax, mortgage or investment advice.
