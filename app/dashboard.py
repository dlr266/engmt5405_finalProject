"""Airbnb360 Streamlit dashboard. Owner: Kezia Mally Puteri.

Run from the repository root: uv run streamlit run app/dashboard.py
Shows the other agents' results unchanged; it never modifies listings or buys property.
"""

import json
import sys
from pathlib import Path

# Streamlit runs the file inside app/, so make repository-level modules importable.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from src.common.data import load_tables
from src.graph.build_graph import run_listing
from src.graph.run import to_plain
from workflows.report_store import save_approval
from workflows.demo_run_store import load_demo_run, save_demo_run


st.set_page_config(page_title="Airbnb360 | Chicago host advisor", page_icon="🏠", layout="wide")
st.title("Airbnb360")
st.caption("Chicago short-term rental decision support · September 19, 2026 data snapshot")
st.warning(
    "Advisory only. Figures are estimates or assumptions, not verified booking income. "
    "Registration flags are not legal determinations. No listings or financial accounts are changed."
)


def explain_agent(name, result):
    """One consistent, inspectable panel per agent."""
    labels = {"market": "Market intelligence", "pricing": "Dynamic pricing",
              "reviews": "Guest reviews", "investment": "Investment & compliance"}
    with st.container(border=True):
        st.subheader(labels[name])
        if result is None:
            st.error("Agent result is unavailable.")
            return
        st.caption("Uncertainty: " + result.get("uncertainty", "unknown").upper())
        st.write(result.get("recommendation", "No recommendation."))
        if name == "investment":
            st.markdown("Official sources: [Chicago Shared Housing](https://chicago.gov/sharedhousing) · "
                        "[Restricted Precincts](https://www.chicityclerk.com/houseshare/restricted-precincts)")
        flags = result.get("flags", [])
        if flags:
            st.warning("Review required: " + "; ".join(map(str, flags)))
        with st.expander("Evidence and sources", expanded=(name == "investment")):
            rows = []
            for item in result.get("evidence", []):
                source = item.get("source", {})
                rows.append({
                    "Claim": item.get("claim_id"), "Label": item.get("label"),
                    "Value": item.get("value"), "Unit": item.get("unit"),
                    "Type": item.get("kind"), "Source": "%s / %s / %s" % (
                        source.get("snapshot_id"), source.get("table"), source.get("column")),
                    "Calculation": source.get("calculation"),
                })
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            else:
                st.info("No numeric evidence is available for this agent.")
        with st.expander("Assumptions and limitations"):
            for assumption in result.get("assumptions", []):
                st.write("• " + str(assumption))


def financial_table(result):
    """Display the scenarios without inventing values or independently computing them."""
    evidence = {e["claim_id"]: e["value"] for e in result.get("evidence", [])}
    rows = []
    for scenario in ("conservative", "base", "optimistic"):
        prefix = "investment." + scenario + "."
        if prefix + "monthly_cash_flow" not in evidence:
            return None
        rows.append({
            "Scenario": scenario.title(),
            "Occupancy (assumed)": "%0.0f%%" % (100 * evidence[prefix + "occupancy"]),
            "Revenue / month": evidence[prefix + "monthly_revenue"],
            "Operating expenses / month": evidence[prefix + "monthly_operating_expenses"],
            "Loan payment / month": evidence[prefix + "monthly_loan_payment"],
            "Cash flow / month": evidence[prefix + "monthly_cash_flow"],
        })
    return pd.DataFrame(rows)


def finance_fields():
    """Collect typed inputs; blank fields intentionally produce no invented scenario."""
    st.sidebar.header("Investment assumptions (optional)")
    st.sidebar.caption("Fill in all financing fields to calculate three cash-flow scenarios.")
    fields = {
        "purchase_price": st.sidebar.text_input("Purchase price (USD)", placeholder="e.g. 300000"),
        "down_payment_percent": st.sidebar.text_input("Down payment (%)", placeholder="e.g. 20"),
        "annual_interest_percent": st.sidebar.text_input("Annual mortgage rate (%)", placeholder="e.g. 6"),
        "loan_term_years": st.sidebar.text_input("Mortgage term (years)", placeholder="e.g. 30"),
        "monthly_fixed_expenses": st.sidebar.text_input("Extra fixed monthly costs (USD)", placeholder="e.g. 150"),
        "nightly_rate": st.sidebar.text_input("Override nightly rate (USD, optional)",
                                               placeholder="blank = short-stay quote from dataset"),
    }
    return {key: value for key, value in fields.items() if value.strip()}


tables = load_tables()
demo = tables["demo_listings"]
listing_rows = tables["listings"].set_index("id")
choices = [int(i) for i in demo["listing_id"]]


def label_listing(listing_id):
    row = listing_rows.loc[listing_id]
    return "%s | %s | %s" % (listing_id, str(row["neighbourhood"]), str(row["room_type"]))


selected_id = st.selectbox("Select one of the Chicago demo listings", choices, format_func=label_listing)
form_inputs = finance_fields()
source = st.sidebar.selectbox("Data source", ["sample", "curated"], index=0)
st.sidebar.caption("The full curated data needs David's data pipeline to have been run first.")

if st.button("Run analysis", type="primary"):
    import os

    os.environ["AIRBNB360_DATA"] = source
    try:
        with st.spinner("Running the four agents and checker..."):
            st.session_state["airbnb360_result"] = run_listing(selected_id, investment_inputs=form_inputs)
            save_demo_run(st.session_state["airbnb360_result"], source=source)
            st.session_state["airbnb360_run_key"] = (selected_id, source)
            st.session_state["airbnb360_approved"] = False
    except Exception as error:
        st.error("Analysis could not run: %s" % error)
        st.session_state.pop("airbnb360_result", None)

if st.button("Load previously saved analysis"):
    existing = load_demo_run(selected_id, source=source)
    if existing:
        st.session_state["airbnb360_result"] = existing
        st.session_state["airbnb360_run_key"] = (selected_id, source)
        st.session_state["airbnb360_approved"] = False
    else:
        st.info("No locally saved result exists for this listing yet. Run the analysis first.")

state = st.session_state.get("airbnb360_result")
if state is None or st.session_state.get("airbnb360_run_key") != (selected_id, source):
    st.info("Select a listing, optionally enter investment assumptions, then click **Run analysis**.")
    st.stop()

if state.get("errors"):
    st.error("Workflow errors: " + "; ".join(state["errors"]))
listing = state.get("listing") or {}
st.markdown("#### " + str(listing.get("name", "Selected listing")))
st.caption(str(listing.get("neighbourhood", "")) + " · " + str(listing.get("room_type", "")))

left, right = st.columns(2)
with left:
    explain_agent("market", state.get("market"))
    explain_agent("reviews", state.get("reviews"))
with right:
    explain_agent("pricing", state.get("pricing"))
    explain_agent("investment", state.get("investment"))

investment = state.get("investment") or {}
scenario_table = financial_table(investment)
if scenario_table is not None:
    st.subheader("Investment sensitivity: three occupancy scenarios")
    st.dataframe(scenario_table, use_container_width=True, hide_index=True)
    st.caption("Revenue is modeled from a nightly asking quote, not realized bookings. Figures are USD per average month.")
else:
    st.info("To see financial scenarios, enter the required assumptions in the sidebar and rerun.")

st.subheader("Independent checker")
checker = state.get("checker") or {}
status = checker.get("status", "UNAVAILABLE")
if status == "PASS":
    st.success("Checker: PASS")
elif status == "FLAG":
    st.warning("Checker: FLAG — review the warnings before approving")
else:
    st.error("Checker: %s — approval disabled" % status)
with st.expander("Checker trace, invalid sources and held items"):
    st.write("**Held evidence:**", checker.get("held_items", []))
    st.write("**Invalid sources:**", checker.get("invalid_sources", []))
    st.code("\n".join(checker.get("trace", [])) or "No trace")

st.subheader("Combined plan and human approval")
strategy = state.get("strategy") or {}
if strategy.get("plan"):
    for index, item in enumerate(strategy["plan"], 1):
        st.write("%s. %s" % (index, item))
    if strategy.get("conflict_rule"):
        st.caption("Conflict resolution: " + strategy["conflict_rule"])
else:
    st.info("No combined recommendation is available; see the checker status.")

placeholders = any("placeholder" in (state.get(agent) or {}).get("flags", []) for agent in
                   ("market", "pricing", "reviews", "investment"))
can_approve = (status in ("PASS", "FLAG") and bool(strategy.get("plan"))
               and not checker.get("held_items") and not checker.get("invalid_sources")
               and not state.get("errors") and not placeholders)
if placeholders:
    st.info("Human approval is disabled until all teammates replace their placeholder agents.")
acknowledged = st.checkbox("I reviewed the evidence and flags, and approve only the advisory recommendations.")
if st.button("Approve for weekly report", disabled=(not can_approve or not acknowledged)):
    try:
        path = save_approval(state)
        st.session_state["airbnb360_approved"] = True
        st.success("Approved report saved locally to: " + str(path))
    except ValueError as error:
        st.error(str(error))

st.download_button("Download full analysis JSON (not automatically approved)",
                   data=json.dumps(to_plain(state), indent=2),
                   file_name="airbnb360_%s_analysis.json" % selected_id,
                   mime="application/json")
st.caption("No email is sent from this page. Only explicitly approved runs enter the weekly-report queue.")
