"""Analysis graph nodes. Each node does one step, and returns only the state keys it changes.

The three branches (report, charts, retirement) catch their own errors and write them to
`errors`, so one failing branch does not stop the others (the job fails only if all fail).
"""

import asyncio
import logging
import time
from datetime import datetime, timezone

from langgraph.runtime import Runtime

from app.graph import memory
from app.services import prices
from app.db import repo
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from app.services.charts import build_charts
from app.services.portfolio import total_value
from app.core.config import JUDGE_ENABLED, JUDGE_MAX_ATTEMPTS, JUDGE_MIN_SCORE, JUDGE_RETRY_BELOW
from app.agents.context import AgentContext
from app.graph.state import AnalysisState

log = logging.getLogger(__name__)

# Shown instead of a report the judge scored below JUDGE_MIN_SCORE
BLOCKED_MESSAGE = {
    "en": "Sorry, this report did not pass the quality check, so it is not shown. Please run a new analysis.",
    "ar": "عذرًا، لم يجتز هذا التقرير فحص الجودة، لذلك لا يظهر. يُرجى تشغيل تحليل جديد.",
}


def context(state: AnalysisState) -> AgentContext:
    user = state["portfolio"]["user"]
    return AgentContext(language=user.get("language") or "en", profile=user,
                        job_id=state["job_id"], previous=state.get("previous"))


# ---------- setup ----------

def start(state: AnalysisState) -> dict:
    job = repo.get_job(state["job_id"])
    if not job:
        log.error("Job %s not found", state["job_id"])
        return {"status": "missing"}
    repo.set_job_status(state["job_id"], "running")
    log.info("ANALYSIS_STARTED job=%s", state["job_id"])
    return {"status": "running", "user_id": job["user_id"], "started_at": time.time(),
            "symbols": repo.user_symbols(job["user_id"]), "errors": []}


async def recall(state: AnalysisState, runtime: Runtime) -> dict:
    return {"previous": await memory.last_analysis(runtime.store, state["user_id"])}


async def tag(state: AnalysisState) -> dict:
    return {"tagged": await tagger.tag_missing(state["symbols"])}


async def update_prices(state: AnalysisState) -> dict:
    updated = await asyncio.to_thread(prices.update_prices, state["symbols"])
    return {"prices_updated": len(updated), "portfolio": repo.load_portfolio(state["user_id"])}


# ---------- branch 1: report <-> judge ----------

async def report(state: AnalysisState) -> dict:
    attempt = state.get("report_attempts", 0) + 1
    previous_draft = state.get("report")
    feedback = state.get("judge") if attempt > 1 else None
    try:
        draft = await reporter.write(state["portfolio"], context(state), feedback,
                                     previous_draft["content"] if previous_draft and feedback else None)
        return {"report": draft, "report_attempts": attempt}
    except Exception as exc:
        log.exception("Reporter failed")
        # keep an earlier draft if a rewrite fails
        return {"report_attempts": attempt, "errors": [f"report_payload: {exc}"],
                "report": previous_draft if feedback else None}


async def review(state: AnalysisState) -> dict:
    """The judge node."""
    if not state.get("report") or not JUDGE_ENABLED:
        return {"judge": None}
    evaluation = await judge.evaluate(state["report"], context(state))
    return {"judge": evaluation.model_dump() if evaluation else None}


def after_review(state: AnalysisState) -> str:
    """Rewrite once more, or accept what we have."""
    verdict = state.get("judge")
    if (state.get("report") and verdict and verdict["score"] < JUDGE_RETRY_BELOW
            and state.get("report_attempts", 0) < JUDGE_MAX_ATTEMPTS):
        log.info("Report scored %.0f, asking for a rewrite", verdict["score"])
        return "report"
    return "accept_report"


def accept_report(state: AnalysisState) -> dict:
    draft = state.get("report")
    if not draft:
        return {"report_payload": None}
    lang = state["portfolio"]["user"].get("language") or "en"
    payload = {
        "content": draft["content"],
        "language": lang,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "agent": "reporter",
    }
    verdict = state.get("judge")
    if verdict:
        passed = verdict["score"] >= JUDGE_MIN_SCORE
        payload["judge"] = {"score": round(verdict["score"]), "feedback": verdict["feedback"],
                            "passed": passed, "attempts": state.get("report_attempts", 1)}
        if not passed:
            log.error("Report scored %.0f (minimum %.0f), hiding it", verdict["score"], JUDGE_MIN_SCORE)
            payload["blocked_content"] = draft["content"]  # kept for debugging, not shown on the website
            payload["content"] = BLOCKED_MESSAGE.get(lang, BLOCKED_MESSAGE["en"])
    return {"report_payload": payload}


# ---------- branches 2 and 3 ----------

async def charts(state: AnalysisState) -> dict:
    try:
        history = await asyncio.to_thread(prices.monthly_history, state["symbols"])  # 12 months of EGX prices
        return {"charts": build_charts(state["portfolio"], history)}
    except Exception as exc:
        log.exception("Charts failed")
        return {"charts": None, "errors": [f"charts_payload: {exc}"]}


async def retirement_plan(state: AnalysisState) -> dict:
    try:
        return {"retirement": await retirement.run(state["portfolio"], context(state))}
    except Exception as exc:
        log.exception("Retirement failed")
        return {"retirement": None, "errors": [f"retirement_payload: {exc}"]}


# ---------- finish ----------

def save(state: AnalysisState) -> dict:
    job_id = state["job_id"]
    results = {"report_payload": state.get("report_payload"), "charts_payload": state.get("charts"),
               "retirement_payload": state.get("retirement")}
    for field, value in results.items():
        if value is not None:
            repo.set_job_payload(job_id, field, value)
    verdict = (state.get("report_payload") or {}).get("judge") or {}
    errors = state.get("errors", [])
    repo.set_job_payload(job_id, "summary_payload", {
        "portfolio_value": round(total_value(state["portfolio"]), 2),
        "report_score": verdict.get("score"),
        "report_attempts": state.get("report_attempts", 0),
        "instruments_tagged": state.get("tagged", []),
        "prices_updated": state.get("prices_updated", 0),
        "used_previous_analysis": bool(state.get("previous")),
        "errors": errors,
        "duration_seconds": round(time.time() - state.get("started_at", time.time()), 1),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    })
    if all(v is None for v in results.values()):
        repo.set_job_status(job_id, "failed", "; ".join(errors) or "Every part of the analysis failed")
        return {"status": "failed"}
    repo.set_job_status(job_id, "completed")
    log.info("ANALYSIS_COMPLETED job=%s", job_id)
    return {"status": "completed"}


async def remember(state: AnalysisState, runtime: Runtime) -> dict:
    if state.get("status") == "completed":
        summary = memory.summarize(state["portfolio"], state.get("report_payload"))
        await memory.save_analysis(runtime.store, state["user_id"], state["job_id"], summary)
    return {}
