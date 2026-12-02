"""Research runs: started from the Research page, live steps reported by the researcher service."""

from fastapi import APIRouter, Header, HTTPException

from app.api.deps import require_key
from app.core.config import RESEARCH_MODE
from app.db import repo
from app.schemas.api import ResearchFinish, ResearchStartRequest

router = APIRouter()

# ---------- research runs (the Research page) ----------

@router.post("/api/research")
def start_research(body: ResearchStartRequest):
    """Start a researcher run from the website. The worker sends it to the researcher service."""
    from app.worker import run_research

    topic = (body.topic or "").strip() or None
    run = repo.create_research_run(topic, body.mode or RESEARCH_MODE)
    run_research.delay(topic, run["id"], run["mode"])
    return {"run_id": run["id"]}


@router.get("/api/research-runs")
def research_runs():
    return {"runs": repo.list_research_runs()}


@router.get("/api/research-runs/{run_id}")
def research_run(run_id: str):
    run = repo.get_research_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found")
    return run


@router.get("/api/research-docs")
def research_docs():
    return {"docs": repo.list_research_docs()}


@router.post("/internal/research-runs/{run_id}/steps")
def add_step(run_id: str, step: dict, x_api_key: str = Header(default="")):
    """The researcher reports each step (e.g. each MCP browser tool call) while it works."""
    require_key(x_api_key)
    repo.add_research_step(run_id, step)
    return {"ok": True}


@router.post("/internal/research-runs/{run_id}/finish")
def finish_run(run_id: str, body: ResearchFinish, x_api_key: str = Header(default="")):
    require_key(x_api_key)
    repo.finish_research_run(run_id, body.status, body.result, body.error)
    return {"ok": True}
