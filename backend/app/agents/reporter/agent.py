"""Reporter agent: writes the Markdown portfolio report.

It has one tool, search_research_notes, and decides itself what to look up for
"Market Context" (at most 2 searches). Its system prompt is built from the runtime
context: language, investor profile and the previous analysis (long-term memory).
When the judge asks for a rewrite, the judge's feedback and the old draft are added
to the request.
"""

from functools import lru_cache

from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware
from langchain_core.messages import ToolMessage

from app.services.portfolio import changes_text, summary_text
from app.agents.context import AgentContext
from app.agents.limits import limits
from app.core.llm import get_model
from app.agents.prompts import compose, system_prompt
from app.agents.reporter.tools import search_research_notes

PROMPT = {"profile": True, "previous": True}  # what the reporter's prompt is built from


@lru_cache
def agent():
    return create_agent(
        get_model(),
        tools=[search_research_notes],
        context_schema=AgentContext,
        middleware=[
            system_prompt("reporter", **PROMPT),
            ToolCallLimitMiddleware(tool_name="search_research_notes", run_limit=2),
            *limits(model_calls=6),  # 2 searches + the report, with room for a refused 3rd search
        ],
        name="reporter",
    )


def task_text(portfolio: dict, previous: dict | None = None, feedback: dict | None = None,
              draft: str | None = None) -> str:
    task = f"Portfolio data:\n{summary_text(portfolio)}{changes_text(portfolio, previous)}"
    if feedback and draft:
        task += (
            f"\n\nA reviewer scored your previous draft {feedback['score']}/100 and said:\n{feedback['feedback']}\n\n"
            f"Write the full report again and fix these points.\n\nPrevious draft:\n{draft}"
        )
    return task


async def write(portfolio: dict, ctx: AgentContext, feedback: dict | None = None, draft: str | None = None) -> dict:
    """Write (or rewrite) the report. Returns what the judge needs to check it."""
    task = task_text(portfolio, ctx.previous, feedback, draft)
    out = await agent().ainvoke({"messages": [{"role": "user", "content": task}]}, context=ctx)
    notes = [m.text for m in out["messages"] if isinstance(m, ToolMessage)]
    return {
        "content": out["messages"][-1].text,
        "instructions": compose("reporter", ctx, **PROMPT),
        "task": task_text(portfolio, ctx.previous),  # the judge checks against the same numbers
        "notes": notes,
    }
