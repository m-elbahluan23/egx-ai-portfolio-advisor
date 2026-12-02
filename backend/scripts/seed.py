"""Load the starter EGX (Egyptian Exchange) stocks into the instruments table.

Run inside the api container:
  docker compose exec api uv run python -m scripts.seed           # add / update the stocks
  docker compose exec api uv run python -m scripts.seed --reset   # first delete ALL data (user, accounts, jobs, instruments, research, memory)
  docker compose exec api uv run python -m scripts.seed --example # also add an example profile with 5 different accounts
  docker compose exec api uv run python -m scripts.seed --reset --example   # start fresh with the example data

Symbols are stored without the ".CA" suffix (COMI, not COMI.CA); services/prices.py adds it for yfinance.
Prices are in EGP and were checked with yfinance on 26 Nov 2026 (each analysis refreshes them).
"""

import sys

from app.core.config import LOCAL_USER_ID
from app.db import repo

EGYPT = {"egypt": 100}
EQUITY = {"equity": 100}


def stock(symbol, name, sector, price):
    return {
        "symbol": symbol,
        "name": name,
        "instrument_type": "stock",
        "current_price": price,
        "allocation_regions": EGYPT,
        "allocation_sectors": {sector: 100},
        "allocation_asset_class": EQUITY,
    }


INSTRUMENTS = [
    # Banks and financial services
    stock("COMI", "Commercial International Bank Egypt (CIB)", "financials", 126.00),
    stock("CIEB", "Credit Agricole Egypt", "financials", 22.69),
    stock("ADIB", "Abu Dhabi Islamic Bank Egypt", "financials", 45.93),
    stock("HRHO", "EFG Holding", "financials", 26.33),
    # Technology and telecom
    stock("FWRY", "Fawry for Banking Technology and Electronic Payments", "technology", 17.25),
    stock("ETEL", "Telecom Egypt", "communication", 139.20),
    # Food and consumer staples
    stock("EAST", "Eastern Company", "consumer_staples", 33.03),
    stock("JUFO", "Juhayna Food Industries", "consumer_staples", 21.85),
    stock("EFID", "Edita Food Industries", "consumer_staples", 20.70),
    # Real estate developers
    stock("TMGH", "Talaat Moustafa Group Holding", "real_estate", 78.95),
    stock("PHDC", "Palm Hills Developments", "real_estate", 11.35),
    stock("EMFD", "Emaar Misr for Development", "real_estate", 12.03),
    stock("ORHD", "Orascom Development Egypt", "real_estate", 10.38),
    # Industrials and construction
    stock("SWDY", "El Sewedy Electric", "industrials", 116.02),
    stock("ORAS", "Orascom Construction", "industrials", 71.05),
    # Materials, fertilizers and chemicals
    stock("ABUK", "Abu Qir Fertilizers and Chemical Industries", "materials", 73.56),
    stock("MFPC", "Misr Fertilizers Production (MOPCO)", "materials", 37.01),
    stock("SKPC", "Sidi Kerir Petrochemicals", "materials", 14.76),
    stock("EGAL", "Egypt Aluminum", "materials", 293.35),
    # Energy
    stock("AMOC", "Alexandria Mineral Oils", "energy", 11.90),
    # Healthcare
    stock("CLHO", "Cleopatra Hospitals Group", "healthcare", 14.20),
    stock("ISPH", "Ibnsina Pharma", "healthcare", 10.03),
    # Consumer discretionary and education
    stock("ORWE", "Oriental Weavers Carpets", "consumer_discretionary", 24.00),
    stock("CIRA", "Cairo for Investment and Real Estate Development (CIRA Education)", "consumer_discretionary", 37.00),
]


# Example data for the local user: start-up answers and accounts with different purposes.
# cash_interest is a yearly rate as a fraction (0.20 = 20%).
EXAMPLE_PROFILE = {
    "language": "en",
    "age": 35,
    "retirement_age": 60,
    "monthly_income_goal": 30000,
    "monthly_savings": 5000,
    "risk_level": "medium",
}

EXAMPLE_ACCOUNTS = [
    {
        "account_name": "Retirement Portfolio",
        "account_purpose": "Long-term growth for retirement in 25 years. Buy and hold Egyptian blue chips.",
        "cash_balance": 15000,
        "cash_interest": 0,
        "positions": {"COMI": 300, "SWDY": 120, "TMGH": 250, "ABUK": 150, "ETEL": 80, "EAST": 400},
    },
    {
        "account_name": "Dividend Income",
        "account_purpose": "Steady dividends to top up monthly income. Prefers defensive, cash-generating companies.",
        "cash_balance": 8000,
        "cash_interest": 0,
        "positions": {"EAST": 600, "ETEL": 150, "MFPC": 300, "JUFO": 500, "EFID": 400},
    },
    {
        "account_name": "Children's Education Fund",
        "account_purpose": "University fees for the children in about 10 years. Moderate risk.",
        "cash_balance": 20000,
        "cash_interest": 0.20,
        "positions": {"CIRA": 400, "CLHO": 600, "ISPH": 1000, "CIEB": 500},
    },
    {
        "account_name": "Growth & Trading",
        "account_purpose": "Higher-risk money for growth ideas, concentrated in fintech and real estate.",
        "cash_balance": 5000,
        "cash_interest": 0,
        "positions": {"FWRY": 1500, "HRHO": 400, "PHDC": 2000, "EMFD": 1500, "ORHD": 1000},
    },
    {
        "account_name": "Emergency Fund",
        "account_purpose": "Six months of expenses kept in cash. Not for investing.",
        "cash_balance": 60000,
        "cash_interest": 0.20,
        "positions": {},
    },
]


def reset() -> None:
    """Remove all data. The local user is re-created on the next API call (or by --example)."""
    repo.reset_all_data()
    print("Deleted all users, accounts, positions, jobs, instruments, research and agent memory")


def load_example() -> None:
    """Fill in the start-up answers and add the example accounts (needs the instruments loaded first)."""
    repo.save_profile(LOCAL_USER_ID, EXAMPLE_PROFILE)
    print(f"  profile  {LOCAL_USER_ID}: age 35, retire at 60, medium risk")
    for spec in EXAMPLE_ACCOUNTS:
        positions = spec["positions"]
        account = repo.create_account(LOCAL_USER_ID, {k: v for k, v in spec.items() if k != "positions"})
        for symbol, quantity in positions.items():
            repo.add_position(str(account["id"]), symbol, quantity)
        print(f"  account  {spec['account_name']:26} {len(positions)} positions, {spec['cash_balance']:,} EGP cash")


def main() -> None:
    if "--reset" in sys.argv:
        reset()
    for inst in INSTRUMENTS:
        repo.upsert_instrument(inst)
        print(f"  loaded {inst['symbol']:5} {inst['name']}")
    total = len(repo.list_instruments())
    print(f"Done: {total} instruments in the database")
    if "--example" in sys.argv:
        load_example()
        print(f"Done: {len(repo.list_accounts(LOCAL_USER_ID))} example accounts")


if __name__ == "__main__":
    main()
