"""Researcher service.

POST /research {"topic": optional, "run_id": optional}

A LangChain agent gets a real browser through the Playwright MCP server, plans its steps
with a todo list and decides by itself which pages to open (agents/researcher/agent.py).

Every step is reported to the API while it happens (when a run_id is given), so the
website's Research page can show live what the agent is doing.
The result is saved via the API's /ingest, but only if it has useful content.
"""

import logging

import httpx
from fastapi import APIRouter, HTTPException

from app.agents.researcher import agent as mcp_research
from app.core.config import INGEST_API_KEY, INGEST_URL
from app.core.llm import model_name
from app.schemas.research import ResearchRequest
from app.services.news_sources import EGYPT_NEWS_URLS, news_search_url
from app.services.step_reporter import StepReporter, describe_tool_call
from app.services.topics import subject_for

log = logging.getLogger("researcher")

router = APIRouter()


@router.get("/health")
def health():
    return {"service": "researcher", "status": "healthy", "model": model_name()}


async def run_agent(topic: str | None, steps: StepReporter):
    subject, query = subject_for(topic)
    # Give the agent an exact first page: the news search with the company name (not the ticker)
    start = EGYPT_NEWS_URLS[0] if query is None else news_search_url(query)
    await steps.step("info", "Topic", subject)
    await steps.step("info", "Start page given to the agent", start)
    note = await mcp_research.run(f"{subject}\nStart page: {start}", steps.step, describe_tool_call)
    return note


@router.post("/research")
async def research(body: ResearchRequest):
    topic = (body.topic or "").strip() or None
    steps = StepReporter(body.run_id)
    log.info("Researching %r", topic)

    try:
        note = await run_agent(topic, steps)
        sources = note.sources
        result = {"saved": False, "topic": note.topic, "analysis": note.analysis, "sources": sources}

        if not note.has_useful_content:
            await steps.step("info", "Nothing useful found", "The note was not saved")
        else:
            response = httpx.post(
                INGEST_URL,
                json={"text": note.analysis, "metadata": {"topic": note.topic, "sources": sources}},
                headers={"x-api-key": INGEST_API_KEY},
                timeout=60,
            )
            if response.status_code != 200:
                raise HTTPException(status_code=502, detail=f"Ingest failed: {response.text}")
            result.update(saved=True, document_id=response.json()["document_id"])
            await steps.step("saved", "Saved to the knowledge base", note.topic)
        await steps.finish("completed", result)
        return result
    except Exception as exc:
        log.exception("Research failed")
        await steps.step("error", "Research failed", str(exc))
        await steps.finish("failed", error=str(exc))
        raise
