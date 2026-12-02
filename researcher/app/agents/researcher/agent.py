"""The research agent ("mcp" mode): browses by itself with the Playwright MCP tools.

create_agent + MCP tools + structured output (ResearchNote) + middleware (trim, summarize,
todo list, limits). run() streams the agent's steps so the Research page can show them live.
"""

import logging
from collections.abc import Awaitable, Callable

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.core.llm import get_model
from app.mcp.client.manager import open_tools
from app.mcp.client.registry import BROWSER_TOOLS
from app.agents.researcher.middleware import MODEL_CALL_LIMIT, readable_output, research_middleware
from app.agents.prompts import load_prompt
from app.schemas.research import ResearchNote

log = logging.getLogger(__name__)

# step(kind, title, detail="", tool=None, **extra) -> reports one live step
Step = Callable[..., Awaitable[None]]


def build_agent(tools: list):
    return create_agent(
        get_model(),
        tools=tools,
        system_prompt=load_prompt("researcher"),
        response_format=ResearchNote,
        middleware=research_middleware(),
        name="researcher",
    )


async def report_update(update: dict, step: Step, describe: Callable[[str, dict], str]) -> ResearchNote | None:
    """Turn one streamed graph update into live steps. Returns the note when it arrives."""
    note = None
    for node_update in update.values():
        if not isinstance(node_update, dict):
            continue
        for msg in node_update.get("messages", []) or []:
            if isinstance(msg, AIMessage):
                for call in msg.tool_calls:
                    if call["name"] == "write_todos":
                        todos = call["args"].get("todos", [])
                        done = sum(t.get("status") == "completed" for t in todos)
                        await step("todos", "Plan", f"{done}/{len(todos)} done", tool="write_todos", todos=todos)
                    else:
                        await step("tool_call", call["name"], describe(call["name"], call["args"]), tool=call["name"])
            elif isinstance(msg, ToolMessage) and msg.name != "write_todos":
                await step("tool_result", "What the agent saw", readable_output(msg.content, 500))
        if node_update.get("structured_response") is not None:
            note = node_update["structured_response"]
    return note


async def write_note_from(messages: list, subject: str) -> ResearchNote:
    """Fallback: turn what the agent read into a note with one structured call.

    Used when the agent stopped without its structured answer (the call limit, or a plain-text
    final message), so the pages it already read are not thrown away.
    """
    read = [f"[{m.name}] {m.text}" for m in messages if isinstance(m, ToolMessage) and m.name != "write_todos"]
    said = [m.text for m in messages if isinstance(m, AIMessage) and m.text]
    material = "\n\n".join(read + said)[-20000:]
    model = get_model().with_structured_output(ResearchNote)
    return await model.ainvoke([
        SystemMessage(load_prompt("researcher")),
        HumanMessage(f"Topic: {subject}\n\nYou already browsed and read the following. Do not browse again; "
                     f"write the research note now from this material only.\n\n<page_text>\n{material}\n</page_text>"),
    ])


async def run(subject: str, step: Step, describe: Callable[[str, dict], str]) -> ResearchNote:
    async with open_tools("playwright") as all_tools:
        tools = [t for t in all_tools if t.name in BROWSER_TOOLS]
        await step("mcp", "Playwright MCP server started", f"{len(all_tools)} browser tools, the agent gets "
                   f"{len(tools)}: " + ", ".join(t.name for t in tools))
        agent = build_agent(tools)
        note, final = None, {}
        async for mode, chunk in agent.astream(
                {"messages": [{"role": "user", "content": f"Topic: {subject}"}]},
                # each model turn takes several graph steps (model, tools, middleware);
                # ModelCallLimitMiddleware is the real limit
                stream_mode=["updates", "values"], config={"recursion_limit": 250}):
            if mode == "updates":
                note = await report_update(chunk, step, describe) or note
            else:
                final = chunk
    note = note or final.get("structured_response")
    if note is None:
        reason = ("model call limit reached" if final.get("run_model_call_count", 0) >= MODEL_CALL_LIMIT
                  else "the agent ended without a structured note")
        await step("llm", "Writing the note from what the agent read", reason)
        note = await write_note_from(final.get("messages", []), subject)
    return note
