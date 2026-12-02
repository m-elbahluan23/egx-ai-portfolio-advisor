"""Load the starter EGX (Egyptian Exchange) stocks into the instruments table.

Run inside the api container:
  docker compose exec api uv run python -m scripts.seed           # add / update the stocks
  docker compose exec api uv run python -m scripts.seed --reset   # first delete ALL data (user, accounts, jobs, instruments, research)

Symbols are stored without the ".CA" suffix (COMI, not COMI.CA); services/prices.py adds it for yfinance.
Prices are in EGP and were checked with yfinance on 26 Nov 2026 (each analysis refreshes them).
"""

import sys

from app.db import repo
from app.db.session import execute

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


def reset() -> None:
    """Remove all data. The local user is re-created with Egypt defaults on the next API call."""
    for table in ["jobs", "positions", "accounts", "instruments", "research_docs", "users"]:
        execute(f"DELETE FROM {table}")
    print("Deleted all users, accounts, positions, jobs, instruments and research documents")


def main() -> None:
    if "--reset" in sys.argv:
        reset()
    for inst in INSTRUMENTS:
        repo.upsert_instrument(inst)
        print(f"  loaded {inst['symbol']:5} {inst['name']}")
    total = len(repo.list_instruments())
    print(f"Done: {total} instruments in the database")


if __name__ == "__main__":
    main()
