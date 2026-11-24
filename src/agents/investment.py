"""Investment & Compliance advisor for Airbnb360. Owner: Kezia Mally Puteri.

The calculations are deterministic and do not require an API key. Cash-flow results
are *scenarios*, never observed returns. Missing financing inputs cause a flag
rather than invented property prices or loan terms.
"""

import math

import pandas as pd

from src.common.config import load_settings
from src.common.contracts import make_evidence, make_result, make_source

AGENT = "investment"
REQUIRED_INPUTS = (
    "purchase_price", "down_payment_percent", "annual_interest_percent",
    "loan_term_years", "monthly_fixed_expenses",
)


def finite_number(value):
    """Convert an entered number to float; reject missing and non-finite values."""
    if isinstance(value, bool) or value is None or pd.isna(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def monthly_loan_payment(principal, annual_interest_percent, loan_term_years):
    """Fixed-payment amortizing mortgage, principal and interest only."""
    months = round(loan_term_years * 12)
    if months <= 0 or principal < 0:
        raise ValueError("Loan term must be positive and principal cannot be negative")
    if principal == 0:
        return 0.0
    rate = annual_interest_percent / 100 / 12
    if rate == 0:
        return principal / months
    return principal * rate / (1 - (1 + rate) ** (-months))


def scenario_numbers(nightly_rate, occupancy, expense_rate, monthly_fixed_expenses, loan_payment):
    """Return expected gross revenue, variable operating costs, net cash flow per month.

    365/12 is average nights per calendar month; occupancy is *assumed*, not
    derived from Airbnb availability fields.
    """
    gross = nightly_rate * (365 / 12) * occupancy
    operating = gross * expense_rate + monthly_fixed_expenses
    return {
        "monthly_revenue": round(gross, 2),
        "monthly_operating_expenses": round(operating, 2),
        "monthly_loan_payment": round(loan_payment, 2),
        "monthly_cash_flow": round(gross - operating - loan_payment, 2),
    }


def _finance_inputs(inputs):
    """Return (validated inputs, problems) without guessing absent values."""
    errors = []
    result = {}
    for key in REQUIRED_INPUTS:
        number = finite_number(inputs.get(key))
        if number is None:
            errors.append("missing_or_invalid_" + key)
        else:
            result[key] = number
    if errors:
        return {}, errors
    if result["purchase_price"] <= 0:
        errors.append("purchase_price_must_be_positive")
    if not 0 <= result["down_payment_percent"] <= 100:
        errors.append("down_payment_percent_out_of_range")
    if result["annual_interest_percent"] < 0:
        errors.append("annual_interest_percent_negative")
    if result["loan_term_years"] <= 0:
        errors.append("loan_term_years_must_be_positive")
    elif result["loan_term_years"] < 1 / 12:
        errors.append("loan_term_shorter_than_one_month")
    if result["monthly_fixed_expenses"] < 0:
        errors.append("monthly_fixed_expenses_negative")
    return (result if not errors else {}), errors


def _nightly_rate(state, inputs, flags):
    """Prefer an explicitly entered rate; otherwise use *short-stay* listed quote."""
    listing = state.get("listing") or {}
    entered = finite_number(inputs.get("nightly_rate"))
    if "nightly_rate" in inputs:
        if entered is None or entered <= 0:
            flags.append("invalid_user_nightly_rate")
            return None, None
        return entered, "user input: nightly_rate"
    observed = finite_number(listing.get("price_per_night"))
    if observed is None or observed <= 0:
        flags.append("nightly_rate_missing: enter a rate to calculate scenarios")
        return None, None
    if listing.get("stay_type") != "short":
        flags.append("non_short_stay_quote: enter a short-stay rate; different quote definitions cannot be mixed")
        return None, None
    return observed, "listings.price_per_night (short-stay advertised quote)"


def run(state):
    """Return investment scenarios and an informational registration/zone check."""
    settings = load_settings()["investment"]
    listing = state.get("listing") or {}
    listing_id = int(state["listing_id"])
    snapshot = state["snapshot_id"]
    inputs = state.get("investment_inputs") or {}
    evidence, flags = [], []
    assumptions = [
        "Occupancy percentages and the operating-expense rate are unverified scenario assumptions from config/decisions.toml.",
        "Advertised nightly quotes are not realized bookings or income; availability does not prove occupancy.",
        "Cash flow includes percentage-based operating expenses, user-entered fixed monthly expenses, and loan principal/interest only.",
        "The model does not calculate taxes, closing costs, appreciation, depreciation, or tax benefits unless included by the user in fixed expenses.",
        "No address-level restricted-zone check is possible from the approximate public coordinates.",
    ]

    # The source only tells us whether a license/registration field is present.
    # An entered identifier is not proof that it is active or appropriate.
    license_value = listing.get("license")
    if isinstance(license_value, str) and license_value.strip():
        evidence.append(make_evidence(
            "investment.license_as_listed", "Registration/license as shown in listing data",
            license_value.strip(), "identifier", "observed",
            make_source(snapshot, "listings", "license", [listing_id], "value"),
        ))
        compliance_text = "A registration or license identifier is displayed; its validity has not been verified."
    else:
        flags.append("registration_not_shown: check the official City of Chicago registry")
        compliance_text = "No registration/license identifier appears in the listing data; manually review applicability."
    flags.append("restricted_zone_not_verified: official precinct-level review required")
    compliance_text += (" Official references: https://chicago.gov/sharedhousing "
                        "and https://www.chicityclerk.com/houseshare/restricted-precincts .")

    rate, rate_origin = _nightly_rate(state, inputs, flags)
    financing, finance_errors = _finance_inputs(inputs)
    flags.extend(finance_errors)
    if rate is None or finance_errors:
        return make_result(
            AGENT,
            compliance_text + " Financial scenarios are unavailable until valid short-stay rate and financing inputs are provided.",
            evidence,
            assumptions + ["No purchase price or financing terms are inferred from the listing dataset."],
            "high", flags,
        )

    expense_rate = finite_number(settings["monthly_expense_rate"])
    occupancies = {
        "conservative": finite_number(settings["occupancy_conservative"]),
        "base": finite_number(settings["occupancy_base"]),
        "optimistic": finite_number(settings["occupancy_optimistic"]),
    }
    if expense_rate is None or not 0 <= expense_rate < 1 or any(
        value is None or not 0 <= value <= 1 for value in occupancies.values()
    ):
        flags.append("invalid_investment_configuration")
        return make_result(AGENT, compliance_text + " Financial settings are invalid.", evidence,
                           assumptions, "high", flags)

    principal = financing["purchase_price"] * (1 - financing["down_payment_percent"] / 100)
    loan_payment = monthly_loan_payment(
        principal, financing["annual_interest_percent"], financing["loan_term_years"]
    )

    # Inputs remain visible as source-labeled *assumptions*. The checker does not
    # independently recompute modeled cash-flow values (known current limitation).
    for key, value in financing.items():
        evidence.append(make_evidence(
            "investment.input." + key, key.replace("_", " ").capitalize(), round(value, 2),
            "USD" if key in ("purchase_price", "monthly_fixed_expenses") else
            ("percent" if key.endswith("percent") else "years"),
            "assumed", make_source(snapshot, "investment_inputs", key, [listing_id], "user entry"),
        ))
    evidence.append(make_evidence(
        "investment.nightly_rate", "Scenario nightly rate", round(rate, 2),
        "USD per night", "assumed" if rate_origin.startswith("user") else "observed",
        make_source(snapshot,
                    "investment_inputs" if rate_origin.startswith("user") else "listings",
                    "nightly_rate" if rate_origin.startswith("user") else "price_per_night",
                    [listing_id], "user entry" if rate_origin.startswith("user") else "value"),
    ))
    evidence.append(make_evidence(
        "investment.operating_expense_rate", "Variable operating expense rate",
        expense_rate, "share", "assumed", make_source(snapshot, "config/decisions.toml",
                                                       "investment.monthly_expense_rate", [listing_id], "setting"),
    ))

    for scenario_name, occupancy in occupancies.items():
        output = scenario_numbers(rate, occupancy, expense_rate,
                                  financing["monthly_fixed_expenses"], loan_payment)
        evidence.append(make_evidence(
            "investment.%s.occupancy" % scenario_name,
            scenario_name.capitalize() + " occupancy assumption", occupancy, "share", "assumed",
            make_source(snapshot, "config/decisions.toml",
                        "investment.occupancy_%s" % scenario_name, [listing_id], "setting"),
        ))
        for name, value in output.items():
            evidence.append(make_evidence(
                "investment.%s.%s" % (scenario_name, name),
                scenario_name.capitalize() + " " + name.replace("_", " "), value,
                "USD per month", "modeled",
                make_source(snapshot, "investment_inputs + listings + config", "scenario inputs",
                            [listing_id], "365/12 * nightly_rate * occupancy, less expenses and P&I"),
            ))

    base_cash_flow = scenario_numbers(rate, occupancies["base"], expense_rate,
                                      financing["monthly_fixed_expenses"], loan_payment)["monthly_cash_flow"]
    verdict = "positive" if base_cash_flow > 0 else ("negative" if base_cash_flow < 0 else "break-even")
    advice = (
        "The assumed base-case monthly cash flow is %s. Review the conservative, base, and optimistic "
        "scenario evidence before making an investment decision. %s No purchase or listing change is made."
        % (verdict, compliance_text)
    )
    return make_result(AGENT, advice, evidence, assumptions, "high", flags)
