"""Researcher service.

POST /research {"topic": optional, "mode": optional, "run_id": optional}

Two ways to research (RESEARCH_MODE in .env):
  - "mcp" (default): a LangChain agent gets a real browser through the Playwright MCP server,
    plans its steps with a todo list and decides by itself which pages to open (agents/researcher/agent.py).
  - "simple": plain code reads fixed pages through the Fetch MCP server and Google News
    headlines, then the LLM only summarises them. Cheaper and more predictable (agents/simple_research/agent.py).

Every step is reported to the API while it happens (when a run_id is given), so the
website's Research page can show live what the agent is doing.
The result is saved via the API's /ingest, but only if it has useful content.
"""

import logging

import httpx
from fastapi import APIRouter, HTTPException

from app.agents.researcher import agent as mcp_research
from app.agents.simple_research import agent as simple_research
from app.core.config import INGEST_API_KEY, INGEST_URL, RESEARCH_MODE
from app.core.llm import model_name
from app.schemas.research import ResearchRequest
from app.services.news_sources import EGYPT_NEWS_URLS, news_search_url
from app.services.step_reporter import StepReporter, describe_tool_call
from app.services.topics import subject_for

log = logging.getLogger("researcher")

router = APIRouter()


@router.get("/health")
def health():
    return {"service": "researcher", "status": "healthy", "model": model_name(), "mode": RESEARCH_MODE}


async def research_mcp(topic: str | None, steps: StepReporter):
    subject, query = subject_for(topic)
    # Give the agent an exact first page: the news search with the company name (not the ticker)
    start = EGYPT_NEWS_URLS[0] if query is None else news_search_url(query)
    await steps.step("info", "Topic", subject)
    await steps.step("info", "Start page given to the agent", start)
    note = await mcp_research.run(f"{subject}\nStart page: {start}", steps.step, describe_tool_call)
    return note, note.sources


async def research_simple(topic: str | None, steps: StepReporter):
    subject, query = subject_for(topic)
    await steps.step("info", "Topic", subject)
    return await simple_research.run(subject, query, steps.step)


@router.post("/research")
async def research(body: ResearchRequest):
    topic = (body.topic or "").strip() or None
    mode = (body.mode or RESEARCH_MODE).lower()
    steps = StepReporter(body.run_id)
    log.info("Researching %r in %s mode", topic, mode)

    try:
        note, sources = await (research_mcp(topic, steps) if mode == "mcp" else research_simple(topic, steps))
        result = {"saved": False, "mode": mode, "topic": note.topic, "analysis": note.analysis, "sources": sources}

        if not note.has_useful_content:
            await steps.step("info", "Nothing useful found", "The note was not saved")
        else:
            response = httpx.post(
                INGEST_URL,
                json={"text": note.analysis, "metadata": {"topic": note.topic, "sources": sources, "mode": mode}},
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
