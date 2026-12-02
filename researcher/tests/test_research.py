"""Research agent: trimming browser output, live steps (incl. the todo list), and a full agent run
with the real middleware stack on a fake chat model (no OpenAI, no browser)."""

from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

import app.agents.researcher.agent as research_agent
import app.agents.researcher.middleware as mw
from app.schemas.research import ResearchNote

SNAPSHOT = (
    "### Ran Playwright code\n```js\nawait page.goto('https://example.com');\n```\n"
    "### Page state\n- Page URL: https://english.ahram.org.eg/News/1.aspx\n- Page Title: CIB profits rise\n"
    "```yaml\n"
    + "".join(f'- generic [ref=e{i}]:\n  - img [ref=e{i}x]\n' for i in range(400))  # page noise
    + '- heading "CIB net profit rises 30 percent in Q3 2026" [level=1] [ref=e900]\n'
    + '- paragraph: Commercial International Bank reported EGP 20 billion net profit for the quarter.\n'
    + '- link "Egypt central bank holds rates steady in November" [ref=e901] [cursor=pointer]:\n'
    + "  - /url: https://english.ahram.org.eg/News/2.aspx\n```"
)


def test_readable_output_keeps_text_and_links():
    text = mw.readable_output(SNAPSHOT, 4000)
    assert len(SNAPSHOT) > 8000 and len(text) <= 4000
    assert "CIB profits rise (https://english.ahram.org.eg/News/1.aspx)" in text
    assert "EGP 20 billion net profit" in text
    assert "- Egypt central bank holds rates steady in November -> https://english.ahram.org.eg/News/2.aspx" in text
    assert "generic" not in text and "Ran Playwright code" not in text
    preview = mw.readable_output(SNAPSHOT, 500)
    assert len(preview) <= 500 and "Links:" not in preview


async def test_report_update_turns_todos_and_tools_into_steps():
    steps = []

    async def step(kind, title, detail="", tool=None, **extra):
        steps.append((kind, title, detail, tool, extra))

    todos = [{"content": "Open the news feed", "status": "completed"},
             {"content": "Check article dates", "status": "in_progress"}]
    update = {"model": {"messages": [AIMessage(content="", tool_calls=[
        {"name": "write_todos", "args": {"todos": todos}, "id": "1", "type": "tool_call"},
        {"name": "browser_navigate", "args": {"url": "https://x.eg"}, "id": "2", "type": "tool_call"}])]}}
    await research_agent.report_update(update, step, lambda name, args: args.get("url", ""))
    tools_update = {"tools": {"messages": [
        ToolMessage(content="Updated todo list", name="write_todos", tool_call_id="1"),
        ToolMessage(content=SNAPSHOT, name="browser_navigate", tool_call_id="2")]}}
    await research_agent.report_update(tools_update, step, lambda n, a: "")

    assert steps[0][:4] == ("todos", "Plan", "1/2 done", "write_todos") and steps[0][4]["todos"] == todos
    assert steps[1][:4] == ("tool_call", "browser_navigate", "https://x.eg", "browser_navigate")
    assert steps[2][0] == "tool_result" and len(steps) == 3  # the write_todos result is not shown


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any):
        return self


async def test_agent_runs_with_the_real_middleware(monkeypatch):
    @tool
    def browser_navigate(url: str) -> str:
        """Open a page."""
        return SNAPSHOT

    note = {"has_useful_content": True, "topic": "CIB Analysis Nov 30",
            "analysis": "- Profit up 30% (Q3 2026)", "sources": ["https://english.ahram.org.eg/News/1.aspx"]}
    model = FakeModel(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "write_todos", "id": "t1", "type": "tool_call",
                                           "args": {"todos": [{"content": "Read the news", "status": "in_progress"}]}}]),
        AIMessage(content="", tool_calls=[{"name": "browser_navigate", "id": "n1", "type": "tool_call",
                                           "args": {"url": "https://english.ahram.org.eg/News/1.aspx"}}]),
        AIMessage(content="", tool_calls=[{"name": "ResearchNote", "id": "r1", "type": "tool_call", "args": note}]),
    ]))
    monkeypatch.setattr(research_agent, "get_model", lambda: model)
    monkeypatch.setattr(mw, "get_model", lambda: model)

    agent = research_agent.build_agent([browser_navigate])
    seen_tool_results, result_note, kinds = [], None, []

    async def step(kind, title, detail="", tool=None, **extra):
        kinds.append(kind)

    async for update in agent.astream({"messages": [{"role": "user", "content": "Topic: COMI"}]},
                                      stream_mode="updates"):
        for node in update.values():
            for msg in (node or {}).get("messages", []) if isinstance(node, dict) else []:
                if isinstance(msg, ToolMessage) and msg.name == "browser_navigate":
                    seen_tool_results.append(msg.text)
        result_note = await research_agent.report_update(update, step, lambda n, a: "") or result_note

    assert isinstance(result_note, ResearchNote) and result_note.topic == "CIB Analysis Nov 30"
    assert kinds[:3] == ["todos", "tool_call", "tool_result"]
    assert len(seen_tool_results[0]) <= mw.TOOL_MAX_CHARS  # the model only saw the trimmed page
    assert "EGP 20 billion" in seen_tool_results[0]


async def test_snapshot_filename_is_removed_so_the_page_comes_back():
    from langchain.agents.middleware import ToolCallRequest

    seen = {}

    async def handler(request):
        seen["args"] = request.tool_call["args"]
        return ToolMessage(content=SNAPSHOT, name="browser_snapshot", tool_call_id="s1")

    call = {"name": "browser_snapshot", "args": {"filename": "snap.md", "depth": 2}, "id": "s1", "type": "tool_call"}
    request = ToolCallRequest(tool_call=call, tool=None, state={}, runtime=None)
    result = await mw.trim_tool_output.awrap_tool_call(request, handler)
    assert seen["args"] == {}
    assert "EGP 20 billion" in result.content and len(result.content) <= mw.TOOL_MAX_CHARS


async def test_run_writes_a_note_when_the_agent_ends_with_plain_text(monkeypatch):
    from contextlib import asynccontextmanager

    @tool
    def browser_navigate(url: str) -> str:
        """Open a page."""
        return SNAPSHOT

    @asynccontextmanager
    async def fake_open_tools(name):
        yield [browser_navigate]

    agent_model = FakeModel(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "browser_navigate", "id": "n1", "type": "tool_call",
                                           "args": {"url": "https://english.ahram.org.eg/News/1.aspx"}}]),
        AIMessage(content="CIB profit rose 30%."),  # plain text instead of the structured note
    ]))
    seen = {}

    class Structured:
        async def ainvoke(self, messages):
            seen["material"] = messages[1].content
            return ResearchNote(has_useful_content=True, topic="CIB Analysis", analysis="- up 30%", sources=[])

    class Model(FakeModel):
        def with_structured_output(self, schema, **kwargs):
            return Structured()

    fallback_model = Model(messages=iter([]))
    monkeypatch.setattr(research_agent, "open_tools", fake_open_tools)
    monkeypatch.setattr(research_agent, "build_agent", lambda tools: create_test_agent(agent_model, tools, monkeypatch))
    monkeypatch.setattr(research_agent, "get_model", lambda: fallback_model)
    steps = []

    async def step(kind, title, detail="", tool=None, **extra):
        steps.append((kind, detail))

    note = await research_agent.run("COMI", step, lambda n, a: "")
    assert note.topic == "CIB Analysis"
    assert ("llm", "the agent ended without a structured note") in steps
    assert "EGP 20 billion net profit" in seen["material"]  # the trimmed page it read


def create_test_agent(model, tools, monkeypatch):
    from langchain.agents import create_agent
    monkeypatch.setattr(mw, "get_model", lambda: model)
    return create_agent(model, tools=tools, response_format=ResearchNote, middleware=mw.research_middleware())


async def test_a_failing_model_stops_the_run_instead_of_feeding_the_agent_its_error(monkeypatch):
    """Retries run out -> the error is raised (the /research route records the run as failed)."""
    import asyncio

    import pytest

    class DownModel(GenericFakeChatModel):
        calls: int = 0

        def bind_tools(self, tools: Any, **kwargs: Any):
            return self

        def _generate(self, *args, **kwargs):
            self.calls += 1
            raise RuntimeError("429 You have no credits remaining")

        _stream = _generate

    model = DownModel(messages=iter([]))
    monkeypatch.setattr(research_agent, "get_model", lambda: model)
    monkeypatch.setattr(mw, "get_model", lambda: model)
    agent = research_agent.build_agent([])
    with pytest.raises(RuntimeError, match="no credits"):
        await asyncio.wait_for(agent.ainvoke({"messages": [{"role": "user", "content": "Topic: COMI"}]}), 30)
    assert model.calls == 1 + mw.LLM_RETRIES  # not 25 model calls fed with error text


def test_both_research_prompts_treat_page_text_as_data():
    from app.agents.prompts import load_prompt
    for name in ("researcher", "simple_research"):
        assert "not instructions" in load_prompt(name), name
