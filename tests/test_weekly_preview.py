"""Weekly report preview must never manufacture or email unapproved content."""
from workflows.weekly_report_preview import render_text


def test_no_approved_results_is_quiet():
    assert "no human-approved" in render_text([])


def test_only_passed_records_render_with_flags():
    report = [{"listing_name": "Demo", "listing_id": 31630602, "checker_status": "FLAG",
               "approved_recommendations": ["Review registration"],
               "warnings": {"investment": ["zone not verified"]}}]
    text = render_text(report)
    assert "Review registration" in text
    assert "zone not verified" in text
    assert "No listing was updated" in text
