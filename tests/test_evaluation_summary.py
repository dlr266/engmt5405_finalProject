"""The project evaluation table builds, and says "not available yet" instead of inventing a number. Owner: Ziling Yan."""
from evals import summary_table


def test_summary_table_builds_with_every_module():
    table = summary_table.build()
    assert set(table["Module"]) >= {"Pricing", "Reviews", "Checker", "Market", "Investment", "Whole workflow"}
    assert table["Result"].astype(str).str.len().min() > 0


def test_missing_results_say_not_available(tmp_path, monkeypatch):
    monkeypatch.setattr(summary_table, "ROOT", tmp_path)
    assert summary_table.pricing_rows()[0]["Result"] == summary_table.NOT_YET
    assert summary_table.review_rows()[0]["Result"] == summary_table.NOT_YET
    assert summary_table.market_rows()[0]["Result"] == summary_table.NOT_YET
    assert summary_table.investment_rows()[0]["Result"] == summary_table.NOT_YET
    assert summary_table.pricing_2025_rows() == []


def test_market_and_investment_rows_read_the_owners_files():
    market = summary_table.market_rows()
    investment = summary_table.investment_rows()
    assert market[0]["Result"] != summary_table.NOT_YET
    assert investment[0]["Result"] != summary_table.NOT_YET
    assert investment[0]["Result"].startswith(("-$", "+$"))
