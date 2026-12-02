"""The analysis graph: branches, the judge <-> report loop, errors, long-term memory.

Agents, prices and the database are replaced with fakes; the graph and its routing are real.
"""

import copy
import uuid

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from app.services import prices
from app.db import repo
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from app.graph import nodes
from app.graph.workflow import build_graph

REPORT = "## Executive Summary\nAll good.\n\n## Recommendations\n- Sell some COMI\n- Keep cash for 6 months\n"


class FakeWorld:
    """Records what the graph did. `scores` is what the judge returns, one per call."""

    def __init__(self, portfolio, scores=(85,)):
        self.portfolio = portfolio
        self.scores = list(scores)
        self.payloads, self.status, self.writes, self.contexts = {}, {}, [], []
        self.fail = set()  # "report", "charts", "retirement"

    def install(self, monkeypatch):
        monkeypatch.setattr(repo, "get_job", lambda job_id: {"id": job_id, "user_id": "local_user"})
        monkeypatch.setattr(repo, "set_job_status", lambda job_id, s, e=None: self.status.update({job_id: (s, e)}))
        monkeypatch.setattr(repo, "user_symbols", lambda uid: ["COMI", "TMGH", "EFIH"])
        monkeypatch.setattr(repo, "load_portfolio", lambda uid: copy.deepcopy(self.portfolio))
        monkeypatch.setattr(repo, "set_job_payload", lambda job_id, f, p: self.payloads.update({f: p}))
        monkeypatch.setattr(prices, "update_prices", lambda symbols: {s: 100.0 for s in symbols})
        monkeypatch.setattr(prices, "monthly_history", self.history)
        monkeypatch.setattr(tagger, "tag_missing", self.tag_missing)
        monkeypatch.setattr(reporter, "write", self.write)
        monkeypatch.setattr(judge, "evaluate", self.evaluate)
        monkeypatch.setattr(retirement, "run", self.retirement)

    async def tag_missing(self, symbols):
        return []

    def history(self, symbols):
        if "charts" in self.fail:
            raise RuntimeError("yahoo down")
        return {}

    async def write(self, portfolio, ctx, feedback=None, draft=None):
        self.contexts.append(ctx)
        self.writes.append(feedback)
        if "report" in self.fail:
            raise RuntimeError("openai down")
        return {"content": REPORT, "instructions": "rules", "task": "data", "notes": []}

    async def evaluate(self, report, ctx):
        return judge.Evaluation(feedback="Uses the real numbers.", score=self.scores.pop(0))

    async def retirement(self, portfolio, ctx):
        if "retirement" in self.fail:
            raise RuntimeError("sim failed")
        return {"analysis": "ok", "simulation": {"success_rate": 90}}


async def run(world, store=None):
    graph = build_graph(InMemorySaver(), store or InMemoryStore())
    job_id = str(uuid.uuid4())
    state = await graph.ainvoke({"job_id": job_id}, {"configurable": {"thread_id": job_id}})
    return state, world.status[job_id]


@pytest.fixture
def world(monkeypatch, portfolio):
    w = FakeWorld(portfolio)
    w.install(monkeypatch)
    return w


async def test_good_report_is_saved_without_rewrite(world):
    state, status = await run(world)
    assert status == ("completed", None)
    assert world.writes == [None]  # written once, no feedback
    assert world.payloads["report_payload"]["judge"] == {
        "score": 85, "feedback": "Uses the real numbers.", "passed": True, "attempts": 1}
    assert world.payloads["summary_payload"]["report_score"] == 85
    assert world.payloads["charts_payload"] and world.payloads["retirement_payload"]


async def test_low_score_is_rewritten_with_feedback(world):
    world.scores = [55, 82]
    await run(world)
    assert len(world.writes) == 2 and world.writes[1]["score"] == 55  # rewrite got the judge's feedback
    assert world.payloads["report_payload"]["judge"]["attempts"] == 2
    assert world.payloads["report_payload"]["judge"]["score"] == 82


async def test_two_bad_drafts_hide_the_report(world):
    world.scores = [20, 10]
    await run(world)
    payload = world.payloads["report_payload"]
    assert payload["judge"]["passed"] is False and payload["content"] == nodes.BLOCKED_MESSAGE["en"]
    assert payload["blocked_content"] == REPORT


async def test_one_failing_branch_still_completes(world):
    world.fail = {"charts"}
    _, status = await run(world)
    assert status[0] == "completed"
    assert "charts_payload" not in world.payloads
    assert any(e.startswith("charts_payload") for e in world.payloads["summary_payload"]["errors"])


async def test_all_branches_failing_fails_the_job(world):
    world.fail = {"report", "charts", "retirement"}
    _, status = await run(world)
    assert status[0] == "failed" and "openai down" in status[1]


async def test_second_analysis_remembers_the_first(world):
    store = InMemoryStore()
    await run(world, store)
    assert world.contexts[0].previous is None  # first analysis: nothing to compare with
    world.scores = [90]
    await run(world, store)
    previous = world.contexts[1].previous
    assert previous["total_value"] == 20000 and previous["weights"]["COMI"] == 60.0
    assert previous["recommendations"] == ["Sell some COMI", "Keep cash for 6 months"]
    assert world.payloads["summary_payload"]["used_previous_analysis"] is True


async def test_missing_job_stops_quietly(monkeypatch, world):
    monkeypatch.setattr(repo, "get_job", lambda job_id: None)
    graph = build_graph(InMemorySaver(), InMemoryStore())
    state = await graph.ainvoke({"job_id": "nope"}, {"configurable": {"thread_id": "nope"}})
    assert state["status"] == "missing" and world.writes == []


async def test_crashed_job_resumes_from_its_last_checkpoint(monkeypatch, world):
    """What the worker does after a crash: the same thread_id, invoked with None, continues the run."""
    calls = {"n": 0}
    real_save = world.payloads.update

    def flaky_payload(job_id, field, payload):
        if field == "summary_payload" and calls["n"] == 0:
            calls["n"] += 1
            raise ValueError("worker died while saving")  # ValueError is not retried by RetryPolicy
        real_save({field: payload})

    monkeypatch.setattr(repo, "set_job_payload", flaky_payload)
    graph = build_graph(InMemorySaver(), InMemoryStore())
    config = {"configurable": {"thread_id": "job-crash"}}
    with pytest.raises(ValueError):
        await graph.ainvoke({"job_id": "job-crash"}, config)
    saved = await graph.aget_state(config)
    assert saved.next == ("save",)  # report, judge, charts, retirement are already checkpointed

    await graph.ainvoke(None, config)  # what app.worker._analyze does for an unfinished job
    assert world.status["job-crash"][0] == "completed"
    assert len(world.writes) == 1  # the report was not written again
