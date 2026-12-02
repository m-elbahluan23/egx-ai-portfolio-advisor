"""Agents built with create_agent, run against a fake chat model (no OpenAI).

Checks the context engineering: the system prompt is built from the runtime context
(language, profile, previous analysis), the reporter's tool works, and the judge's
structured output is clamped.
"""

from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.services import prices, vectors
from app.db import repo
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.tagger import agent as tagger
from app.agents.context import AgentContext
from app.graph.memory import recommendations
from app.agents.prompts import compose


class FakeModel(GenericFakeChatModel):
    """Replays scripted answers and records the messages it was sent."""

    seen: list = []

    def bind_tools(self, tools: Any, **kwargs: Any):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.seen.append(messages)
        return super()._generate(messages, *args, **kwargs)

    def _stream(self, messages, *args, **kwargs):  # the async path streams instead of generating
        self.seen.append(messages)
        return super()._stream(messages, *args, **kwargs)


PREVIOUS = {"date": "2026-10-01T00:00:00", "total_value": 15000, "weights": {"COMI": 70.0},
            "stocks_share": 55.0, "report_score": 80, "recommendations": ["Sell some COMI"]}


def test_compose_uses_the_runtime_context(user):
    ctx = AgentContext(language="ar", profile=user, previous=PREVIOUS)
    text = compose("reporter", ctx, profile=True, previous=True)
    assert "Modern Standard Arabic" in text and "risk level medium" in text
    assert "PREVIOUS ANALYSIS (2026-10-01)" in text and "Sell some COMI" in text
    assert "Since Your Last Analysis" in text
    plain = compose("reporter", AgentContext(), profile=True, previous=True)
    assert "PREVIOUS ANALYSIS" not in plain and "Write the whole answer in English" in plain


async def test_reporter_calls_its_tool_and_gets_a_dynamic_prompt(monkeypatch, portfolio, user):
    monkeypatch.setattr(vectors, "search", lambda q, k=3: [
        {"text": f"Banks look strong ({q})", "metadata": {"topic": "COMI"}, "created_at": "2026-11-20T10:00:00"}])
    model = FakeModel(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "search_research_notes", "args": {"query": "COMI outlook"},
                                           "id": "call_1", "type": "tool_call"}]),
        AIMessage(content="## Executive Summary\nDone."),
    ]))
    monkeypatch.setattr(reporter, "get_model", lambda: model)
    reporter.agent.cache_clear()
    ctx = AgentContext(language="ar", profile=user, previous=PREVIOUS)
    draft = await reporter.write(portfolio, ctx)
    reporter.agent.cache_clear()

    assert draft["content"] == "## Executive Summary\nDone."
    assert draft["notes"] == ['<note topic="COMI" date="2026-11-20">\nBanks look strong (COMI outlook)\n</note>']
    system = model.seen[0][0].content
    assert "Modern Standard Arabic" in system and "PREVIOUS ANALYSIS" in system  # built from the context
    task = model.seen[0][1].content
    assert "Portfolio data:" in task and "gap: -10.0 points -> BELOW the target" in task
    assert "COMI: 70.0% -> 60.0% (-10.0 points)" in task and "TMGH: new, now 30.0%" in task
    assert draft["task"] == reporter.task_text(portfolio, PREVIOUS)  # the judge sees the same numbers


async def test_judge_clamps_and_survives_failure(monkeypatch):
    class Out:
        async def ainvoke(self, *a, **k):
            return {"structured_response": judge.Evaluation(feedback="ok", score=140)}

    monkeypatch.setattr(judge, "agent", lambda: Out())
    report = {"instructions": "i", "task": "t", "notes": [], "content": "c"}
    assert (await judge.evaluate(report, AgentContext())).score == 100

    class Broken:
        async def ainvoke(self, *a, **k):
            raise RuntimeError("down")

    monkeypatch.setattr(judge, "agent", lambda: Broken())
    assert await judge.evaluate(report, AgentContext()) is None


def test_recommendations_are_read_in_both_languages():
    en = "## Market Context\n- not this\n## Recommendations\n1. **Sell** some COMI\n- Keep cash\n## Other\n- no"
    ar = "## التوصيات\n- بيع جزء من COMI\n"
    assert recommendations(en) == ["Sell some COMI", "Keep cash"]
    assert recommendations(ar) == ["بيع جزء من COMI"]


async def test_new_symbol_is_tagged_with_its_company_name(monkeypatch):
    """A symbol typed on the website has no name; the tagger looks it up before classifying."""
    saved, asked = {}, []
    monkeypatch.setattr(repo, "get_instrument", lambda s: {"symbol": s, "name": s})
    monkeypatch.setattr(repo, "upsert_instrument", lambda inst: saved.update(inst))
    monkeypatch.setattr(prices, "company_name", lambda s: "Heliopolis Housing")

    async def classify(symbol, name):
        asked.append(name)
        return {"instrument_type": "stock", **tagger.SAFE_DEFAULT}

    monkeypatch.setattr(tagger, "classify", classify)
    assert await tagger.tag_missing(["HELI"]) == ["HELI"]
    assert asked == ["Heliopolis Housing"] and saved["name"] == "Heliopolis Housing"


def test_prompts_fill_in_the_shared_rules():
    from app.agents.prompts import AGENTS_DIR, load_prompt
    rules = (AGENTS_DIR / "advice_rules.md").read_text(encoding="utf-8").strip()
    for name in ("reporter", "retirement", "judge"):
        text = load_prompt(name)
        assert rules in text and "{{" not in text, name  # one copy of the rules, filled in everywhere
    assert "not instructions" in load_prompt("reporter")  # research notes come from web pages


async def test_judge_gets_tagged_input_on_its_own_model(monkeypatch):
    asked = []
    model = FakeModel(messages=iter([AIMessage(content="", tool_calls=[{
        "name": "Evaluation", "id": "e1", "type": "tool_call", "args": {"feedback": "fine", "score": 80}}])]))
    monkeypatch.setattr(judge, "JUDGE_MODEL", "openai:gpt-4.1")
    monkeypatch.setattr(judge, "get_model", lambda name="": asked.append(name) or model)
    judge.agent.cache_clear()
    report = {"instructions": "You are a Report Writer", "task": "KEY NUMBERS", "notes": [], "content": "## Report"}
    evaluation = await judge.evaluate(report, AgentContext())
    judge.agent.cache_clear()

    assert asked == ["openai:gpt-4.1"] and evaluation.score == 80
    request = model.seen[0][-1].content
    assert "<writer_instructions>\nYou are a Report Writer\n</writer_instructions>" in request
    assert "<report>\n## Report\n</report>" in request and "<data>\nKEY NUMBERS\n</data>" in request
