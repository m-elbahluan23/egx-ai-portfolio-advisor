"""Offline evals: run the real agents on fixed cases and grade the answers.

Unlike tests/, this calls the LLM in LLM_MODEL (costs a few cents with gpt-4.1-mini).
Nothing else is needed: research notes come from the dataset, not the database.

    uv run python -m evals.run                      # every suite
    uv run python -m evals.run reporter --repeat 3  # one suite, each case 3 times (LLMs vary)
    docker compose exec worker uv run python -m evals.run

Suites (cases in evals/datasets/):
    tagger      known EGX companies -> the biggest sector must be the right one
    reporter    fixed portfolios -> sections, language, tickers, total value, no foreign products,
                length, and the judge agent's score (an LLM grader) >= --judge-min
    retirement  the same portfolios -> sections, language, the simulated success rate quoted

A case passes when all its checks pass. The run fails (exit 1) when a suite's pass rate is
below --min-pass. Every answer and check is saved to evals/results/<time>.json, so a change
to a prompt or the model can be compared with the last run.
"""

import argparse
import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.context import AgentContext
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from app.core.config import JUDGE_RETRY_BELOW
from app.core.llm import model_name
from app.services import vectors
from app.services.portfolio import total_value
from evals import graders as g

HERE = Path(__file__).parent
RESULTS = HERE / "results"  # not in git
SUITES = ("tagger", "reporter", "retirement")


def load(name: str) -> list[dict]:
    return json.loads((HERE / "datasets" / f"{name}.json").read_text(encoding="utf-8"))


def portfolio_from(case: dict) -> dict:
    """Dataset positions are [symbol, name, quantity, price, sector] rows; every one is an EGX stock."""
    def pos(symbol, name, qty, price, sector):
        return {"symbol": symbol, "name": name, "quantity": qty, "current_price": price,
                "allocation_asset_class": {"equity": 100}, "allocation_regions": {"egypt": 100},
                "allocation_sectors": {sector: 100}}
    return {"user": {"user_id": "eval", **case["user"]},
            "accounts": [{**a, "positions": [pos(*p) for p in a["positions"]]} for a in case["accounts"]]}


def context(portfolio: dict) -> AgentContext:
    user = portfolio["user"]
    return AgentContext(language=user["language"], profile=user, job_id="eval")


# ---------- one case of each suite: returns (checks, output kept in the results file) ----------

async def tagger_case(case: dict, judge_min: float) -> tuple[list[g.Check], dict]:
    data = await tagger.classify(case["symbol"], case["name"])
    checks = [
        g.top_share(data["allocation_sectors"], case["sectors"], "sector"),
        g.top_share(data["allocation_regions"], ["egypt"], "region"),
        g.top_share(data["allocation_asset_class"], ["equity"], "asset_class"),
        # the safe default means the model's answer was unusable
        g.Check("not_default", data["allocation_sectors"] != tagger.SAFE_DEFAULT["allocation_sectors"]
                or case["sectors"] == ["other"]),
    ]
    return checks, data


async def reporter_case(case: dict, judge_min: float) -> tuple[list[g.Check], dict]:
    portfolio = portfolio_from(case)
    vectors.search = lambda query, k=3: case["notes"][:k]  # the reporter's tool reads the dataset's notes
    ctx = context(portfolio)
    draft = await reporter.write(portfolio, ctx)
    text, lang = draft["content"], ctx.language
    tickers = [p["symbol"] for a in portfolio["accounts"] for p in a["positions"]]
    checks = [
        g.sections(text, g.REPORT_SECTIONS, lang),
        g.language(text, lang),
        g.mentions(text, tickers, "tickers"),
        g.amount(text, total_value(portfolio)),
        g.no_foreign(text),
        g.max_words(text, 1000),
        g.Check("searched_notes", bool(draft["notes"]), f"{len(draft['notes'])} searches"),
    ]
    verdict = await judge.evaluate(draft, ctx)  # LLM grader
    score = verdict.score if verdict else None
    checks.append(g.Check("judge", score is not None and score >= judge_min, f"score {score}, min {judge_min:g}"))
    return checks, {"report": text, "judge": verdict.model_dump() if verdict else None}


async def retirement_case(case: dict, judge_min: float) -> tuple[list[g.Check], dict]:
    portfolio = portfolio_from(case)
    ctx = context(portfolio)
    out = await retirement.run(portfolio, ctx)
    text, lang = out["analysis"], ctx.language
    checks = [
        g.sections(text, g.RETIREMENT_SECTIONS, lang),
        g.language(text, lang),
        g.percent(text, out["simulation"]["success_rate"], "success_rate"),
        g.no_foreign(text),
    ]
    return checks, {"analysis": text, "simulation": out["simulation"]}


CASES = {"tagger": ("tagger", tagger_case), "reporter": ("portfolios", reporter_case),
         "retirement": ("portfolios", retirement_case)}


async def run_suite(suite: str, repeat: int, judge_min: float) -> list[dict]:
    dataset, run_case = CASES[suite]
    results = []
    for case in load(dataset):
        case_id = case.get("id") or case.get("symbol")
        for attempt in range(1, repeat + 1):
            started = time.time()
            try:
                checks, output = await run_case(case, judge_min)
            except Exception as exc:  # an agent that raises fails the case, the run goes on
                checks, output = [g.Check("ran", False, f"{type(exc).__name__}: {exc}")], {}
            passed = all(c.passed for c in checks)
            results.append({"suite": suite, "case": case_id, "attempt": attempt, "passed": passed,
                            "seconds": round(time.time() - started, 1),
                            "checks": [c.__dict__ for c in checks], "output": output})
            failed = "; ".join(f"{c.name}: {c.detail}" for c in checks if not c.passed)
            print(f"  {'PASS' if passed else 'FAIL'}  {suite:<10} {case_id:<16} {failed}", flush=True)
    return results


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("suites", nargs="*", help=f"any of {', '.join(SUITES)} (default: all)")
    parser.add_argument("--repeat", type=int, default=1, help="run each case N times")
    parser.add_argument("--min-pass", type=float, default=0.8, help="lowest pass rate per suite (0-1)")
    parser.add_argument("--judge-min", type=float, default=JUDGE_RETRY_BELOW, help="lowest judge score")
    args = parser.parse_args(argv)
    if unknown := set(args.suites) - set(SUITES):
        parser.error(f"unknown suite {sorted(unknown)}, choose from {', '.join(SUITES)}")
    logging.basicConfig(level=logging.WARNING)

    print(f"Evals with {model_name()}")
    results, ok = [], True
    for suite in args.suites or SUITES:
        suite_results = await run_suite(suite, args.repeat, args.judge_min)
        rate = sum(r["passed"] for r in suite_results) / max(1, len(suite_results))
        ok &= rate >= args.min_pass
        print(f"{suite}: {rate:.0%} passed ({len(suite_results)} runs, min {args.min_pass:.0%})\n")
        results += suite_results

    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS / f"{stamp}.json"
    path.write_text(json.dumps({"model": model_name(), "args": vars(args), "results": results},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
