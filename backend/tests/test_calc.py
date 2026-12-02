"""Plain-Python maths: portfolio totals, charts, Monte Carlo, risk targets."""

import random

from app.db import repo
from app.services import charts, monte_carlo
from app.services.portfolio import (
    changes_text, exposure, profile_text, stock_weights, stocks_share, summary_text, top_holdings, total_value,
)


def test_total_value_includes_cash(portfolio):
    assert total_value(portfolio) == 20000


def test_exposure_by_sector(portfolio):
    assert exposure(portfolio, "allocation_sectors") == {"financials": 6000, "real_estate": 3000, "technology": 1000}
    assert exposure(portfolio, "allocation_asset_class", include_cash=True) == {"cash": 10000, "equity": 10000}


def test_top_holdings_and_weights(portfolio):
    assert top_holdings(portfolio, 2) == [("COMI", 6000), ("TMGH", 3000)]
    assert stock_weights(portfolio) == {"COMI": 60.0, "TMGH": 30.0, "EFIH": 10.0}
    assert stocks_share(portfolio) == 50.0


def test_summary_and_profile_text(portfolio, user):
    text = summary_text(portfolio)
    assert "Total portfolio value: EGP 20,000.00" in text and "COMI" in text and "Investor:" not in text
    assert "risk level medium (target 60% stocks / 40% safer assets)" in profile_text(user)


def test_summary_gives_key_numbers_with_their_base(portfolio):
    text = summary_text(portfolio)
    assert "Stocks: 50.0% of everything; target from the risk level: 60%; gap: -10.0 points -> BELOW" in text
    assert "Each stock's share of the money in stocks: COMI 60.0%, TMGH 30.0%, EFIH 10.0%" in text
    assert "Sectors, share of the money in stocks: financials 60.0%, real_estate 30.0%, technology 10.0%" in text
    portfolio["user"]["asset_class_targets"] = {"equity": 30, "safe": 70}
    assert "ABOVE the target" in summary_text(portfolio)


def test_changes_since_last_analysis(portfolio):
    assert changes_text(portfolio, None) == ""
    previous = {"date": "2026-11-01T00:00:00", "total_value": 25000, "stocks_share": 80.0,
                "weights": {"COMI": 50.0, "SWDY": 50.0}}
    text = changes_text(portfolio, previous)
    assert "EGP 25,000 -> EGP 20,000 (-20.0%)" in text and "80.0% -> 50.0%" in text
    assert "COMI: 50.0% -> 60.0% (+10.0 points)" in text
    assert "TMGH: new, now 30.0%" in text and "SWDY: sold (was 50.0%)" in text


def test_build_charts(portfolio):
    history = {"COMI": [("2026-01", 80.0), ("2026-02", 100.0)]}
    result = charts.build_charts(portfolio, history)
    assert set(result) == {"actual_vs_target", "value_history", "asset_allocation", "sectors", "concentration"}
    assert result["concentration"]["data"][0] == {"key": "COMI", "name": "Commercial International Bank",
                                                  "value": 6000, "percent": 60.0}
    assert "COMI" in result["concentration"]["explain"]["en"]  # above the 20% line
    assert result["actual_vs_target"]["data"][0] == {"key": "stocks", "actual": 50.0, "target": 60}
    assert result["value_history"]["data"] == [{"date": "2026-01", "value": 14800}, {"date": "2026-02", "value": 16000}]


def test_monte_carlo_is_repeatable_and_sane(portfolio):
    weights = monte_carlo.allocation_weights(portfolio)
    assert round(weights["equity"], 2) == 0.5 and round(weights["cash"], 2) == 0.5
    random.seed(42)
    first = monte_carlo.monte_carlo(20000, 30, 60, 60000, 240000, weights)
    random.seed(42)
    second = monte_carlo.monte_carlo(20000, 30, 60, 60000, 240000, weights)
    assert first == second
    assert 0 <= first["success_rate"] <= 100
    assert len(first["bands"]) == monte_carlo.PLAN_TO_AGE - 30 + 1
    seed = monte_carlo.seed_for(20000, 30, 60, weights)
    assert seed == monte_carlo.seed_for(20000, 30, 60, weights)  # same plan, same seed
    a = monte_carlo.monte_carlo(20000, 30, 60, 60000, 240000, weights, seed=seed)
    random.seed(1)  # the global random state does not matter when a seed is given
    b = monte_carlo.monte_carlo(20000, 30, 60, 60000, 240000, weights, seed=seed)
    assert a == b
    assert first["value_at_retirement_p10"] <= first["value_at_retirement_p50"] <= first["value_at_retirement_p90"]
    text = monte_carlo.explain(first, 60, 20000)
    assert str(first["success_rate"]) in text["en"] and "جنيه" in text["ar"]


def test_save_profile_targets(monkeypatch):
    saved = {}
    monkeypatch.setattr(repo, "get_or_create_user", lambda uid: {"user_id": uid})
    monkeypatch.setattr(repo, "update_user", lambda uid, data: saved.update(data) or data)
    repo.save_profile("u", {"language": "ar", "age": 40, "retirement_age": 65,
                            "monthly_income_goal": 10000, "monthly_savings": 2000, "risk_level": "high"})
    assert saved["asset_class_targets"] == {"equity": 80, "safe": 20}
    assert saved["years_until_retirement"] == 25 and saved["target_retirement_income"] == 120000
    assert saved["region_targets"] == {"egypt": 100} and saved["onboarded"] is True
