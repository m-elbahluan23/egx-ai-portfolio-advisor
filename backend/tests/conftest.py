"""Shared test data. Tests never call OpenAI, the database or the internet."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable
os.environ.setdefault("OPENAI_API_KEY", "sk-test-not-used")
os.environ["LANGSMITH_TRACING"] = "false"


@pytest.fixture
def user() -> dict:
    return {
        "user_id": "local_user", "language": "en", "age": 30, "retirement_age": 60,
        "monthly_income_goal": 20000, "monthly_savings": 5000, "risk_level": "medium",
        "asset_class_targets": {"equity": 60, "safe": 40},
    }


@pytest.fixture
def portfolio(user) -> dict:
    """COMI 6,000 + TMGH 3,000 + EFIH 1,000 in stocks, plus 10,000 cash = EGP 20,000."""
    def pos(symbol, name, qty, price, sector):
        return {"symbol": symbol, "name": name, "quantity": qty, "current_price": price,
                "allocation_asset_class": {"equity": 100}, "allocation_regions": {"egypt": 100},
                "allocation_sectors": {sector: 100}}
    return {
        "user": user,
        "accounts": [
            {"account_name": "Main", "cash_balance": 10000, "positions": [
                pos("COMI", "Commercial International Bank", 60, 100, "financials"),
                pos("TMGH", "Talaat Moustafa Group", 30, 100, "real_estate"),
            ]},
            {"account_name": "Second", "cash_balance": 0, "positions": [
                pos("EFIH", "e-finance", 10, 100, "technology"),
            ]},
        ],
    }
