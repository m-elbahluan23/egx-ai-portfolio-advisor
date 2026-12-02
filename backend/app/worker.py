"""Celery worker: the job queue consumer and the 2-hour research schedule.

Start it with:  celery -A app.worker worker -B --loglevel=info
  -B also runs "beat", the scheduler, inside the same process.
"""

import asyncio
import logging

import httpx
from celery import Celery

from app.core.config import RESEARCH_SCHEDULE_ENABLED, RESEARCHER_URL, VALKEY_URL

log = logging.getLogger(__name__)

app = Celery("advisor", broker=VALKEY_URL)
app.conf.task_acks_late = True            # a job is only removed from the queue when it finishes
app.conf.worker_prefetch_multiplier = 1   # take one job at a time
app.conf.broker_connection_retry_on_startup = True
# If the worker dies mid-job, Valkey gives the job back after this many seconds (default 1 hour),
# and the analysis graph continues from its last checkpoint. Longer than any job (research: 5 min).
app.conf.broker_transport_options = {"visibility_timeout": 15 * 60}
app.conf.task_reject_on_worker_lost = True  # a killed child process puts its job back on the queue

if RESEARCH_SCHEDULE_ENABLED:
    app.conf.beat_schedule = {
        "research-every-2-hours": {"task": "advisor.worker.run_research", "schedule": 2 * 60 * 60},
    }


@app.task(name="advisor.worker.run_analysis")
def run_analysis(job_id: str) -> None:
    _run_async(_analyze(job_id))


async def _analyze(job_id: str) -> None:
    """Run the analysis graph for one job, with its state saved in PostgreSQL after every step.

    thread_id = job_id. If the worker died in the middle of this job, Celery delivers it
    again (task_acks_late) and the graph continues from its last saved step.
    """
    from app.graph.checkpointer import postgres_persistence
    from app.graph.workflow import build_graph

    async with postgres_persistence() as (checkpointer, store):
        graph = build_graph(checkpointer, store)
        config = {"configurable": {"thread_id": job_id}, "run_name": "analysis",
                  "metadata": {"job_id": job_id}, "tags": ["analysis"]}
        saved = await graph.aget_state(config)
        if saved.next:  # unfinished run for this job: continue it
            log.info("Resuming job %s at %s", job_id, saved.next)
            await graph.ainvoke(None, config)
        else:
            await graph.ainvoke({"job_id": job_id}, config)


# One event loop per worker process, kept open for every job.
# asyncio.run() would make a new loop per job and close it afterwards, but the OpenAI client
# keeps connections from the old (closed) loop, and the next job fails with "Event loop is closed".
_loop: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    global _loop
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_loop)
    return _loop.run_until_complete(coro)


@app.task(name="advisor.worker.run_research")
def run_research(topic: str | None = None, run_id: str | None = None, mode: str | None = None) -> dict:
    """Ask the researcher service to research a topic (or pick one itself).

    Every run is recorded in research_runs so the Research page can show it.
    Runs started by the 2-hour schedule have no run_id yet, so one is created here.
    `mode` is ignored (there is only one research mode now); it stays so jobs queued earlier still run.
    """
    from app.db import repo

    if run_id is None:
        run_id = repo.create_research_run(topic, trigger="schedule")["id"]
    try:
        response = httpx.post(
            f"{RESEARCHER_URL}/research",
            json={"topic": topic, "run_id": run_id},
            timeout=300,
        )
        response.raise_for_status()
    except Exception as exc:
        repo.finish_research_run(run_id, "failed", error=str(exc))
        raise
    log.info("Research done: %s", response.json().get("topic"))
    return response.json()
