"""Latest share prices in EGP with yfinance (replaces Polygon).

EGX stocks are listed on Yahoo Finance with a ".CA" suffix (Cairo): COMI -> COMI.CA.
If yfinance fails (offline, unknown symbol), the last saved price is kept.
"""

import logging

import yfinance as yf

from app.db import repo

log = logging.getLogger(__name__)

EXCHANGE_SUFFIX = ".CA"


def yahoo_symbol(symbol: str) -> str:
    return symbol if "." in symbol or symbol.startswith("^") else symbol + EXCHANGE_SUFFIX


def latest_price(symbol: str) -> float | None:
    try:
        history = yf.Ticker(yahoo_symbol(symbol)).history(period="5d")
        if history.empty:
            return None
        return float(history["Close"].iloc[-1])
    except Exception as exc:  # network errors, bad symbols
        log.warning("Price lookup failed for %s: %s", symbol, exc)
        return None


def company_name(symbol: str) -> str | None:
    """The company's name from Yahoo Finance (HELI -> "Heliopolis Housing ..."), or None."""
    try:
        info = yf.Ticker(yahoo_symbol(symbol)).info or {}
        name = info.get("longName") or info.get("shortName")
        return name.strip() if name and name.strip().upper() != symbol.upper() else None
    except Exception as exc:
        log.warning("Name lookup failed for %s: %s", symbol, exc)
        return None


def monthly_history(symbols: list[str]) -> dict[str, list[tuple[str, float]]]:
    """Month-end closing prices for the last 12 months: {symbol: [("2026-01", 120.5), ...]}."""
    history = {}
    for symbol in symbols:
        try:
            closes = yf.Ticker(yahoo_symbol(symbol)).history(period="1y", interval="1mo")["Close"].dropna()
            history[symbol] = [(ts.strftime("%Y-%m"), float(v)) for ts, v in closes.items()]
        except Exception as exc:
            log.warning("History lookup failed for %s: %s", symbol, exc)
    return history


def update_prices(symbols: list[str]) -> dict[str, float]:
    """Fetch and save prices. Returns the ones that were updated."""
    updated = {}
    for symbol in symbols:
        price = latest_price(symbol)
        if price is not None:
            repo.set_price(symbol, price)
            updated[symbol] = price
    log.info("Updated %d of %d prices", len(updated), len(symbols))
    return updated
