"""Checker agent. Owner: Ziling Yan.

The checker runs after the four advisor agents and before the strategy agent.
It never trusts a number it is given. For every agent result it:

1. checks the result follows the contract (docs/contracts.md),
2. checks every listing ID in every source exists in the data,
3. recomputes every "observed" number from the table, column, listing IDs and calculation
   named in its source, and compares it with the reported value,
4. checks "modeled" and "assumed" numbers are real numbers and their listing IDs exist,
5. checks every number written in the recommendation text also appears in the evidence,
6. when a source lists the reviews behind a number ("review_ids", and optionally "review_quotes"),
   checks each review exists for that listing, each quote is copied exactly from its review,
   and a count equals the number of distinct reviews listed.

Status:
- FAIL: a result is missing or broken, a listing ID does not exist, a source column does not exist,
  or a recomputed number does not match. The run stops before the strategy agent.
- FLAG: every number checks out, but a person should look at something
  (agent flags, high uncertainty, a number that could not be recomputed, a number in the text with no evidence).
- PASS: everything was checked and matched.

held_items holds claim IDs kept out of the final plan. When a whole result is unusable
(missing or not following the contract), it holds the agent's name, for example "pricing",
which is what the strategy agent looks for.

Settings come from the [checker] section of config/decisions.toml.
"""
import math
import re

import pandas as pd

from src.common.config import load_settings
from src.common.contracts import ADVISOR_AGENTS, find_result_problems, make_checker_result
from src.common.data import default_source, load_table, load_tables

# Calculations the checker can recompute. Each takes a pandas Series of the selected values.
CALCULATIONS = {
    "value": lambda values: values.iloc[0] if len(values) == 1 else None,
    "median": lambda values: values.median(),
    "mean": lambda values: values.mean(),
    "average": lambda values: values.mean(),
    "min": lambda values: values.min(),
    "max": lambda values: values.max(),
    "sum": lambda values: values.sum(),
    "count": lambda values: values.count(),
    "std": lambda values: values.std(),
}

# Numbers in text such as "$1,234.50", "58%" or "4.8". A number glued to letters or digits (like "2026-09-19") is skipped below.
NUMBER_IN_TEXT = re.compile(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(%?)")


def run(state):
    """Take the shared state and return one checker result."""
    settings = load_settings()["checker"]
    checker = Checker(state, settings)
    for name in ADVISOR_AGENTS:
        checker.check_agent(name, state.get(name))
    return checker.result()


class Checker:
    """Collects the trace, held items and the worst status while each agent is checked."""

    def __init__(self, state, settings):
        self.state = state
        self.tolerance = settings["number_tolerance"]
        self.missing_source_status = settings["missing_source_status"]
        self.low_confidence_status = settings["low_confidence_status"]
        self.trace = []
        self.held_items = []
        self.invalid_sources = []
        self.statuses = []
        self.seen_claim_ids = set()
        self._tables = {}

    # ----- results -------------------------------------------------------------

    def note(self, status, line):
        """Record one check. status is "PASS", "FLAG" or "FAIL"."""
        self.statuses.append(status)
        self.trace.append("%s %s" % (status, line))

    def result(self):
        if "FAIL" in self.statuses:
            status = "FAIL"
        elif "FLAG" in self.statuses:
            status = "FLAG"
        else:
            status = "PASS"
        return make_checker_result(status=status, invalid_sources=self.invalid_sources,
                                   held_items=self.held_items, trace=self.trace)

    def hold(self, claim_id, invalid=False):
        if claim_id not in self.held_items:
            self.held_items.append(claim_id)
        if invalid and claim_id not in self.invalid_sources:
            self.invalid_sources.append(claim_id)

    # ----- one agent -----------------------------------------------------------

    def check_agent(self, name, result):
        if result is None:
            self.note("FAIL", "%s: no result (the agent did not run or it crashed)" % name)
            self.hold(name)
            return

        problems = find_result_problems(result)
        if problems:
            self.note("FAIL", "%s: does not follow the contract: %s" % (name, "; ".join(problems)))
            self.hold(name)
            return
        self.note("PASS", "%s: follows the contract" % name)

        if result["flags"]:
            self.note("FLAG", "%s: agent raised flags: %s" % (name, "; ".join(result["flags"])))
        if result["uncertainty"] == "high":
            self.note(self.low_confidence_status, "%s: agent says its uncertainty is high" % name)

        for item in result["evidence"]:
            self.check_evidence(name, item)
        self.check_numbers_in_text(name, result)

    # ----- one evidence item ---------------------------------------------------

    def check_evidence(self, name, item):
        claim_id = item["claim_id"]
        if claim_id in self.seen_claim_ids:
            self.note("FLAG", "%s: claim ID used twice" % claim_id)
        self.seen_claim_ids.add(claim_id)

        source = item["source"]
        if not source["listing_ids"] and item["kind"] != "assumed":
            self.note(self.missing_source_status, "%s: source lists no listing IDs" % claim_id)
            self.hold(claim_id, invalid=self.missing_source_status == "FAIL")
            return

        table, id_column = self.get_table(source)
        if table is None:
            if item["kind"] == "observed":
                self.note("FLAG", "%s: table '%s' for snapshot %s is not available here, so the number "
                                  "was not recomputed" % (claim_id, source["table"], source["snapshot_id"]))
            return

        missing_ids = self.missing_listing_ids(source["listing_ids"], table, id_column)
        if missing_ids:
            self.note("FAIL", "%s: listing IDs not in the data: %s" % (claim_id, missing_ids[:5]))
            self.hold(claim_id, invalid=True)
            return

        if "review_ids" in source and not self.check_review_citations(claim_id, item, source):
            return

        if item["kind"] == "observed":
            self.check_observed(claim_id, item, source, table, id_column)
        elif item["kind"] == "modeled":
            if not is_number(item["value"]):
                self.note("FAIL", "%s: modeled value is not a number: %r" % (claim_id, item["value"]))
                self.hold(claim_id, invalid=True)
            else:
                self.note("PASS", "%s: modeled value is a number and its listing IDs exist" % claim_id)
        else:  # assumed
            self.note("PASS", "%s: assumed input, listed as an assumption" % claim_id)

    def check_observed(self, claim_id, item, source, table, id_column):
        column = source["column"]
        if column not in table.columns:
            self.note(self.missing_source_status, "%s: column '%s' is not in table '%s'"
                      % (claim_id, column, source["table"]))
            self.hold(claim_id, invalid=True)
            return

        calculation = calculation_name(source["calculation"])
        function = CALCULATIONS.get(calculation)
        if function is None:
            self.note("FLAG", "%s: calculation '%s' is not one the checker can recompute"
                      % (claim_id, source["calculation"]))
            return

        rows = table[table[id_column].isin(source["listing_ids"])]
        values = rows[column].dropna()
        if calculation != "count" and len(values) == 0:
            self.note("FAIL", "%s: column '%s' has no values for these listings" % (claim_id, column))
            self.hold(claim_id, invalid=True)
            return
        if calculation == "value" and len(values) != 1:
            self.note("FAIL", "%s: 'value' needs exactly one row, found %d" % (claim_id, len(values)))
            self.hold(claim_id, invalid=True)
            return

        expected = to_plain(function(values))
        if self.same_value(item["value"], expected):
            self.note("PASS", "%s: recomputed %s of %s = %s, matches" % (claim_id, calculation, column, expected))
        else:
            self.note("FAIL", "%s: reported %s, but %s of %s is %s" % (claim_id, item["value"], calculation,
                                                                    column, expected))
            self.hold(claim_id, invalid=True)

    # ----- reviews cited in a source -------------------------------------------

    def check_review_citations(self, claim_id, item, source):
        """Check the reviews a number is built from. Return False (and hold the claim) if any check fails."""
        reviews = load_tables()["reviews"]
        mine = reviews[reviews["listing_id"].isin(source["listing_ids"])]
        text_by_id = dict(zip(mine["review_id"].astype(str), mine["comments"].astype(str)))
        review_ids = [str(review_id) for review_id in source["review_ids"]]

        unknown = [review_id for review_id in review_ids if review_id not in text_by_id]
        if unknown:
            self.note("FAIL", "%s: review IDs not found for this listing: %s" % (claim_id, unknown[:5]))
            self.hold(claim_id, invalid=True)
            return False

        for citation in source.get("review_quotes", []):
            review_id = str(citation.get("review_id"))
            quote = str(citation.get("quote", ""))
            if review_id not in review_ids or not quote or quote not in text_by_id.get(review_id, ""):
                self.note("FAIL", "%s: quote is not copied exactly from review %s: %r" % (claim_id, review_id,
                                                                                         quote[:60]))
                self.hold(claim_id, invalid=True)
                return False

        if "count" in str(source["calculation"]).lower() and is_number(item["value"]):
            distinct = len(set(review_ids))
            if item["value"] != distinct:
                self.note("FAIL", "%s: reported %s, but the source lists %d distinct reviews"
                          % (claim_id, item["value"], distinct))
                self.hold(claim_id, invalid=True)
                return False

        self.note("PASS", "%s: %d cited reviews exist and every quote matches" % (claim_id, len(review_ids)))
        return True

    # ----- numbers written in the recommendation text ---------------------------

    def check_numbers_in_text(self, name, result):
        evidence_values = [item["value"] for item in result["evidence"] if is_number(item["value"])]
        missing = []
        for match in NUMBER_IN_TEXT.finditer(result["recommendation"]):
            if is_part_of_word(result["recommendation"], match):
                continue
            number = float(match.group(1).replace(",", "") + (match.group(2) or ""))
            is_percent = match.group(3) == "%"
            if not any(self.text_matches(number, is_percent, value) for value in evidence_values):
                missing.append(match.group(0).strip())
        if missing:
            self.note("FLAG", "%s: numbers in the advice with no evidence item: %s" % (name, ", ".join(missing)))

    def text_matches(self, number, is_percent, value):
        """A number in text matches a value only if it is exactly that value or that value rounded.

        No 1% tolerance here: agents write their evidence numbers into the text, so a text number that is
        merely close (for example $279 when the evidence says $278) is a different number.
        """
        candidates = [value, round(value), round(value, 1), round(value, 2)]
        if is_percent:
            candidates += [value * 100, round(value * 100), round(value * 100, 1)]
        return any(float(number) == float(candidate) for candidate in candidates)

    # ----- helpers -------------------------------------------------------------

    def same_value(self, reported, expected):
        """True if two numbers match within the tolerance or after rounding, or two texts are equal.

        Agents often round to whole dollars, so a reported 25 for a true 25.4 is accepted
        even though it is more than 1% off.
        """
        if is_number(reported) and is_number(expected):
            reported, expected = float(reported), float(expected)
            # Rounding is only accepted when it changes the number by a small share:
            # whole numbers from 10 up, one decimal from 1 up, two decimals always.
            allowed_digits = [2] + ([1] if abs(expected) >= 1 else []) + ([0] if abs(expected) >= 10 else [])
            if any(reported == round(expected, digits) for digits in allowed_digits):
                return True
            if expected == 0:
                return abs(reported) <= self.tolerance
            return abs(reported - expected) <= self.tolerance * abs(expected)
        return str(reported) == str(expected)

    def get_table(self, source):
        """Return (table, name of its listing ID column), or (None, None) if the table is not available."""
        name = source["table"]
        snapshot = source["snapshot_id"]
        key = (name, snapshot)
        if key not in self._tables:
            self._tables[key] = self.load(name, snapshot)
        table = self._tables[key]
        if table is None:
            return None, None
        id_column = "listing_id" if "listing_id" in table.columns else "id"
        if id_column not in table.columns:
            return None, None
        return table, id_column

    def load(self, name, snapshot):
        """Load a table for one snapshot. Never fall back to another snapshot's table."""
        if snapshot == self.state["snapshot_id"]:
            main_tables = load_tables()
            if name in main_tables:
                return main_tables[name]
            file_names = [name, "%s_%s" % (name, snapshot)]
        else:
            file_names = ["%s_%s" % (name, snapshot)]   # for example listings_2026-06-24
        for file_name in file_names:
            try:
                table = load_table(file_name, default_source())
            except FileNotFoundError:
                continue
            if "snapshot_id" in table.columns and not (table["snapshot_id"].astype(str) == snapshot).all():
                continue
            return table
        return None

    def missing_listing_ids(self, listing_ids, table, id_column):
        """Listing IDs that exist neither in the source table nor in the listings of this run's snapshot.

        A listings table from another snapshot (for a backtest) is checked against itself.
        A reviews table is also checked against the listings, because a listing can have no reviews.
        """
        known = set(table[id_column].tolist())
        known |= set(load_tables()["listings"]["id"].tolist())
        return [listing_id for listing_id in listing_ids if listing_id not in known]


def calculation_name(text):
    """The calculation's first word, so "value as listed" reads as "value" and "Median" as "median"."""
    words = re.findall(r"[a-z]+", str(text).lower())
    return words[0] if words else ""


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def to_plain(value):
    """Turn numpy numbers into plain Python numbers."""
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and pd.isna(value):
        return None
    return value


def is_part_of_word(text, match):
    """Skip numbers glued to letters, digits or dashes, like dates "2026-09-19" or names "R22000081479"."""
    end = match.end(2) if match.group(2) else match.end(1)
    after = text[end:end + 1]
    before = text[match.start() - 1:match.start()] if match.start() > 0 else ""
    return bool(re.match(r"[\w-]", after) and not after.isspace()) or before in ("-", "/")
