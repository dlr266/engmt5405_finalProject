"""Offline, no-email preview of exactly what n8n is allowed to report.

Run: uv run python -m workflows.weekly_report_preview
Only explicitly approved runs appear; does not send emails.
"""
from workflows.report_store import load_approvals


def render_text(reports):
    if not reports:
        return "Airbnb360 weekly report: no human-approved recommendations to send."
    lines = ["Airbnb360 weekly report (advisory only)", ""]
    for report in reports:
        lines += ["Listing: %s (%s)" % (report["listing_name"], report["listing_id"]),
                  "Checker: %s" % report["checker_status"]]
        lines.extend("- " + item for item in report["approved_recommendations"])
        warnings = ["%s: %s" % (agent, warning) for agent, items in report.get("warnings", {}).items()
                    for warning in items]
        if warnings:
            lines += ["Flags for review:"] + ["  * " + warning for warning in warnings]
        lines += [""]
    lines.append("No listing was updated. No compliance or investment outcome is guaranteed.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render_text(load_approvals()))
