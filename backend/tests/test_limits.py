"""Every agent stops when the model keeps failing or never finishes (agents/limits.py).

Regression: with OpenAI answering 429 "no credits", the judge called the model forever.
"""

import asyncio

import pytest
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.agents import limits
from app.agents.context import AgentContext
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from app.core.config import LLM_RETRIES
from app.services import vectors

REPORT = {"instructions": "i", "task": "t", "notes": [], "content": "c"}


class DownModel(GenericFakeChatModel):
    """Every call fails, like an API key with no credits."""

    calls: int = 0

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, *args, **kwargs):
        self.calls += 1
        raise RuntimeError("429 You have no credits remaining")

    def _stream(self, *args, **kwargs):
        self.calls += 1
        raise RuntimeError("429 You have no credits remaining")


class SearchForeverModel(GenericFakeChatModel):
    """Answers every call with another tool call and never writes the report."""

    calls: int = 0

    def bind_tools(self, tools, **kwargs):
        return self

    def _next(self):
        self.calls += 1
        return AIMessage(content="", tool_calls=[{"name": "search_research_notes", "args": {"query": "q"},
                                                  "id": f"call_{self.calls}", "type": "tool_call"}])

    def _generate(self, *args, **kwargs):
        from langchain_core.outputs import ChatGeneration, ChatResult
        return ChatResult(generations=[ChatGeneration(message=self._next())])

    def _stream(self, *args, **kwargs):
        from langchain_core.outputs import ChatGenerationChunk
        from langchain_core.messages import AIMessageChunk
        msg = self._next()
        yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[
            {"name": c["name"], "args": '{"query": "q"}', "id": c["id"], "index": 0} for c in msg.tool_calls]))


@pytest.fixture
def use_model(monkeypatch):
    """Give every agent `model`, with no wait between retries."""
    monkeypatch.setattr(limits, "RETRY_DELAY", 0.0)
    modules = (judge, reporter, retirement, tagger)

    def use(model):
        for module in modules:
            monkeypatch.setattr(module, "get_model", lambda *name: model)
            module.agent.cache_clear()
        return model

    yield use
    for module in modules:
        module.agent.cache_clear()


async def bounded(coro):
    return await asyncio.wait_for(coro, timeout=20)  # the old code never returned


async def test_judge_gives_up_after_its_retries(use_model):
    model = use_model(DownModel(messages=iter([])))
    assert await bounded(judge.evaluate(REPORT, AgentContext())) is None
    assert model.calls == 1 + LLM_RETRIES


async def test_tagger_falls_back_to_the_safe_default(use_model):
    model = use_model(DownModel(messages=iter([])))
    data = await bounded(tagger.classify("COMI", "Commercial International Bank"))
    assert data == {"instrument_type": "stock", **tagger.SAFE_DEFAULT}
    assert model.calls == 1 + LLM_RETRIES


async def test_reporter_and_retirement_raise_so_the_graph_records_an_error(use_model, portfolio):
    model = use_model(DownModel(messages=iter([])))
    with pytest.raises(RuntimeError, match="no credits"):
        await bounded(reporter.write(portfolio, AgentContext()))
    with pytest.raises(RuntimeError, match="no credits"):
        await bounded(retirement.run(portfolio, AgentContext()))
    assert model.calls == 2 * (1 + LLM_RETRIES)


async def test_a_model_that_never_finishes_hits_the_call_cap(use_model, monkeypatch, portfolio):
    monkeypatch.setattr(vectors, "search", lambda q, k=3: [])
    model = use_model(SearchForeverModel(messages=iter([])))
    with pytest.raises(ModelCallLimitExceededError):
        await bounded(reporter.write(portfolio, AgentContext()))
    assert model.calls == 6
