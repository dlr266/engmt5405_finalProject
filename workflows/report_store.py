"""Local report storage for approved Airbnb360 outputs (no secrets in git).

Owned by Person 5. The dashboard writes approved results here; the weekly
report workflow reads only this approved directory.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.graph.run import to_plain


def approved_dir():
    """Local private folder, outside the Git repository by default."""
    return Path(os.getenv("AIRBNB360_REPORT_DIR", str(Path.home() / ".airbnb360" / "approved")))


def build_approval(state):
    """Refuse to approve FAIL/placeholder/unreviewed results."""
    check = state.get("checker") or {}
    if check.get("status") not in ("PASS", "FLAG"):
        raise ValueError("The checker must return PASS or FLAG before approval")
    if check.get("held_items") or check.get("invalid_sources"):
        raise ValueError("The checker held or rejected evidence; approval is blocked")
    strategy = state.get("strategy")
    if not strategy or not strategy.get("plan"):
        raise ValueError("No combined plan is available for approval")
    if state.get("errors"):
        raise ValueError("The run contains errors and cannot be approved")
    for name in ("market", "pricing", "reviews", "investment"):
        result = state.get(name) or {}
        if "placeholder" in result.get("flags", []):
            raise ValueError("The %s agent is still a placeholder" % name)

    listing = state.get("listing") or {}
    return {
        "listing_id": int(state["listing_id"]),
        "listing_name": str(listing.get("name") or "Listing"),
        "snapshot_id": str(state["snapshot_id"]),
        "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "approval_status": "human_approved",
        "checker_status": check["status"],
        "checker_trace": to_plain(check.get("trace", [])),
        "warnings": {name: (state.get(name) or {}).get("flags", []) for name in
                     ("market", "pricing", "reviews", "investment")},
        "approved_recommendations": to_plain(strategy["plan"]),
        "evidence": {name: to_plain((state.get(name) or {}).get("evidence", [])) for name in
                     ("market", "pricing", "reviews", "investment")},
        "advisory_only": True,
    }


def save_approval(state, directory=None):
    """Write one approved JSON file per listing, atomically."""
    approval = build_approval(state)
    directory = Path(directory) if directory else approved_dir()
    directory.mkdir(parents=True, exist_ok=True)
    filename = directory / (str(approval["listing_id"]) + ".json")
    tmp = filename.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(approval, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(filename)
    return filename


def load_approvals(directory=None):
    """Read only formally approved JSON records; skip corrupt files."""
    directory = Path(directory) if directory else approved_dir()
    if not directory.exists():
        return []
    reports = []
    for filename in sorted(directory.glob("*.json")):
        try:
            item = json.loads(filename.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if item.get("approval_status") == "human_approved" and item.get("advisory_only") is True:
            reports.append(item)
    return reports
