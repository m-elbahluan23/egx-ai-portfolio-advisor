"""Deterministic graders: plain checks on an agent's answer, no LLM.

Each grader returns a Check. A case passes when all its checks pass. The LLM grader
(the judge agent's score) is in run.py, because it calls the model.
"""

import re
from dataclasses import dataclass

REPORT_SECTIONS = ["Executive Summary", "Portfolio Composition", "Diversification and Risk",
                   "Market Context", "Recommendations"]
RETIREMENT_SECTIONS = ["Retirement Readiness", "What the Simulation Shows", "Key Risks", "Recommendations"]
# The app covers EGX stocks only; the prompts forbid foreign products
FOREIGN = ["S&P", "Nasdaq", "MSCI", "Vanguard", "iShares", "Dow Jones"]
ARABIC = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def headings(text: str) -> list[str]:
    return [line.lstrip("#").strip() for line in text.splitlines() if line.startswith("#")]


def sections(text: str, expected: list[str], language: str) -> Check:
    """English answers use the exact headings; Arabic ones translate them, so only count them."""
    found = headings(text)
    if language == "ar":
        return Check("sections", len(found) >= len(expected), f"{len(found)} headings, want {len(expected)}")
    lower = [h.lower() for h in found]
    missing = [s for s in expected if not any(s.lower() in h for h in lower)]
    return Check("sections", not missing, f"missing {missing}" if missing else "")


def language(text: str, lang: str) -> Check:
    """Share of Arabic letters among all letters. Tickers and company names stay in Latin letters."""
    arabic, latin = len(ARABIC.findall(text)), len(LATIN.findall(text))
    share = arabic / max(1, arabic + latin)
    passed = share > 0.6 if lang == "ar" else share < 0.01
    return Check("language", passed, f"{share:.0%} Arabic letters, want {lang}")


def mentions(text: str, words: list[str], name: str = "mentions") -> Check:
    missing = [w for w in words if w not in text]
    return Check(name, not missing, f"missing {missing}" if missing else "")


def amount(text: str, value: float, name: str = "total_value") -> Check:
    """The amount appears as written in the data (EGP 20,000) or without the comma."""
    plain = f"{value:,.0f}"
    return Check(name, plain in text or plain.replace(",", "") in text, f"want {plain}")


def percent(text: str, value: float, name: str) -> Check:
    """The percentage appears as given (72.4%) or rounded (72%)."""
    forms = {f"{value:g}%", f"{round(value)}%", f"{value:.1f}%"}
    western = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789."))
    found = any(f in western or f.replace("%", "٪") in western for f in forms)
    return Check(name, found, f"want one of {sorted(forms)}")


def no_foreign(text: str) -> Check:
    found = [w for w in FOREIGN if w.lower() in text.lower()]
    return Check("no_foreign", not found, f"found {found}" if found else "")


def max_words(text: str, limit: int) -> Check:
    n = len(text.split())
    return Check("length", n <= limit, f"{n} words, max {limit}")


def top_share(shares: dict[str, float], allowed: list[str], name: str) -> Check:
    """The biggest share is one of the allowed names (some companies fit two sectors)."""
    top = max(shares, key=shares.get) if shares else None
    return Check(name, top in allowed, f"got {top}, want {allowed}")
