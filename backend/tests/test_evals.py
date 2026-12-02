"""The eval graders and the eval runner, with the agents replaced (no LLM).

The evals themselves call the real model and are run by hand: python -m evals.run
"""

import json

from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from evals import graders as g
from evals import run

GOOD_REPORT = """## Executive Summary
Your portfolio is worth EGP 20,000. COMI, TMGH and FWRY are your stocks.
## Portfolio Composition
## Diversification and Risk
## Market Context
## Recommendations
- Move some cash into EGX stocks."""


def test_sections_and_language():
    assert g.sections(GOOD_REPORT, g.REPORT_SECTIONS, "en").passed
    missing = g.sections("## Executive Summary\n## Recommendations", g.REPORT_SECTIONS, "en")
    assert not missing.passed and "Market Context" in missing.detail
    arabic = "## الملخص\nمحفظتك تساوي 20,000 جنيه وفيها COMI.\n## ب\n## ج\n## د\n## هـ"
    assert g.sections(arabic, g.REPORT_SECTIONS, "ar").passed
    assert g.language(arabic, "ar").passed and not g.language(arabic, "en").passed
    assert g.language(GOOD_REPORT, "en").passed and not g.language(GOOD_REPORT, "ar").passed


def test_numbers_tickers_and_rules():
    assert g.amount(GOOD_REPORT, 20000).passed and g.amount("EGP 20000", 20000).passed
    assert not g.amount(GOOD_REPORT, 21000).passed
    assert g.mentions(GOOD_REPORT, ["COMI", "FWRY"]).passed
    assert not g.mentions(GOOD_REPORT, ["SWDY"]).passed
    assert g.percent("success rate 72.4%", 72.4, "rate").passed
    assert g.percent("about 72%", 72.4, "rate").passed
    assert g.percent("نسبة النجاح ٧٢٫٤٪", 72.4, "rate").passed  # Arabic digits and percent sign
    assert not g.percent("about 80%", 72.4, "rate").passed
    assert g.no_foreign(GOOD_REPORT).passed and not g.no_foreign("Buy an S&P 500 fund").passed
    assert g.top_share({"financials": 80, "technology": 20}, ["financials"], "sector").passed
    assert not g.top_share({"energy": 100}, ["real_estate"], "sector").passed


def test_datasets_are_valid():
    for case in run.load("tagger"):
        assert case["symbol"] and case["name"] and case["sectors"]
    for case in run.load("portfolios"):
        portfolio = run.portfolio_from(case)
        assert portfolio["user"]["language"] in ("en", "ar")
        assert all(p["current_price"] > 0 for a in portfolio["accounts"] for p in a["positions"])


async def test_runner_grades_and_saves(monkeypatch, tmp_path):
    async def classify(symbol, name):
        return {"instrument_type": "stock", "allocation_regions": {"egypt": 100},
                "allocation_sectors": {"financials": 100}, "allocation_asset_class": {"equity": 100}}

    async def write(portfolio, ctx, feedback=None, draft=None):
        tickers = " ".join(p["symbol"] for a in portfolio["accounts"] for p in a["positions"])
        value = f"{run.total_value(portfolio):,.0f}"
        return {"content": GOOD_REPORT.replace("COMI, TMGH and FWRY", tickers).replace("20,000", value),
                "notes": ["a note"], "instructions": "", "task": ""}

    async def evaluate(draft, ctx):
        return judge.Evaluation(feedback="fine", score=85)

    async def plan(portfolio, ctx):
        return {"analysis": "## Retirement Readiness\n## What the Simulation Shows\n## Key Risks\n"
                            "## Recommendations\nSuccess rate 72.4%.", "simulation": {"success_rate": 72.4}}

    monkeypatch.setattr(tagger, "classify", classify)
    monkeypatch.setattr(reporter, "write", write)
    monkeypatch.setattr(judge, "evaluate", evaluate)
    monkeypatch.setattr(retirement, "run", plan)
    monkeypatch.setattr(run, "RESULTS", tmp_path)

    exit_code = await run.main(["--min-pass", "0.2"])
    saved = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    by_suite = {}
    for r in saved["results"]:
        by_suite.setdefault(r["suite"], []).append(r["passed"])

    assert exit_code == 0
    # the fake tagger answers "financials" for everything: the 2 banks and Fawry (payments) pass
    assert sum(by_suite["tagger"]) == 3 and len(by_suite["tagger"]) == len(run.load("tagger"))
    # the Arabic portfolio fails the language check, the two English ones pass
    assert by_suite["reporter"] == [True, False, True] and by_suite["retirement"] == [True, False, True]
    assert await run.main(["tagger"]) == 1  # 3 of 15 is below the default 80%
