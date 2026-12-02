"""Long-term memory: what each analysis found, kept between analyses.

Stored in the LangGraph store (PostgresStore in the existing database; InMemoryStore in tests)
under the namespace ("users", <user_id>, "analyses"):
  key "latest"   -> the most recent completed analysis (read by the next one)
  key <job_id>   -> every analysis, for history
The reporter gets "latest" through its runtime context and writes "Since Your Last Analysis".
"""

import re
from datetime import datetime, timezone

from langgraph.store.base import BaseStore

from app.services.portfolio import stock_weights, stocks_share, total_value

MAX_RECOMMENDATIONS = 5


def namespace(user_id: str) -> tuple[str, ...]:
    return ("users", user_id, "analyses")


def recommendations(markdown: str) -> list[str]:
    """The bullet lines under the "Recommendations" heading (English or Arabic report)."""
    found, inside = [], False
    for line in markdown.splitlines():
        heading = re.match(r"^\s*#{1,6}\s*(.+)$", line)
        if heading:
            title = heading.group(1).lower()
            inside = "recommendation" in title or "توصي" in title
            continue
        item = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.+)$", line)
        if inside and item:
            found.append(re.sub(r"\*\*|__", "", item.group(1)).strip()[:300])
    return found[:MAX_RECOMMENDATIONS]


def summarize(portfolio: dict, report_payload: dict | None) -> dict:
    """What is worth remembering about one analysis."""
    report_payload = report_payload or {}
    judge = report_payload.get("judge") or {}
    shown = report_payload.get("content", "") if judge.get("passed", True) else ""
    return {
        "date": datetime.now(timezone.utc).isoformat(),
        "total_value": round(total_value(portfolio), 2),
        "weights": stock_weights(portfolio),
        "stocks_share": stocks_share(portfolio),
        "report_score": judge.get("score"),
        "recommendations": recommendations(shown),
    }


async def last_analysis(store: BaseStore | None, user_id: str) -> dict | None:
    if store is None:
        return None
    item = await store.aget(namespace(user_id), "latest")
    return item.value if item else None


async def save_analysis(store: BaseStore | None, user_id: str, job_id: str, summary: dict) -> None:
    if store is None:
        return
    await store.aput(namespace(user_id), job_id, summary)
    await store.aput(namespace(user_id), "latest", {**summary, "job_id": job_id})
