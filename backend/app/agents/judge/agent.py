"""Judge agent: a second LLM checks the reporter's report.

It gets the reporter's exact instructions, the data, the research notes the reporter
looked up, and the report, and returns a score from 0 to 100 with short feedback
(structured output). The analysis graph uses the score to ask for a rewrite or to
hide a bad report.
"""

import logging
from functools import lru_cache

from langchain.agents import create_agent
from pydantic import BaseModel, Field

from app.agents.context import AgentContext
from app.agents.limits import limits
from app.core.config import JUDGE_MODEL
from app.core.llm import get_model
from app.agents.prompts import system_prompt

log = logging.getLogger(__name__)


class Evaluation(BaseModel):
    feedback: str = Field(description="2-4 sentences: what is good, what is wrong, and why it got this score")
    score: float = Field(description="0 = wrong or misleading report, 100 = outstanding report")


@lru_cache
def agent():
    return create_agent(
        get_model(JUDGE_MODEL),  # empty = LLM_MODEL
        context_schema=AgentContext,
        response_format=Evaluation,
        middleware=[system_prompt("judge"), *limits(model_calls=3)],
        name="judge",
    )


def request_text(report: dict) -> str:
    """Each part in its own tag, so the writer's instructions are not read as the judge's own."""
    notes = "\n\n".join(report.get("notes") or []) or "(the writer looked up no research notes)"
    return (
        f"<writer_instructions>\n{report['instructions']}\n</writer_instructions>\n\n"
        f"<data>\n{report['task']}\n</data>\n\n"
        f"<notes>\n{notes}\n</notes>\n\n"
        f"<report>\n{report['content']}\n</report>\n\n"
        "Evaluate the report in <report> and respond with your feedback and score."
    )


async def evaluate(report: dict, ctx: AgentContext) -> Evaluation | None:
    """Score a report. Returns None if the judge itself fails (no made-up score)."""
    try:
        out = await agent().ainvoke({"messages": [{"role": "user", "content": request_text(report)}]}, context=ctx)
        evaluation: Evaluation = out["structured_response"]
        evaluation.score = max(0.0, min(100.0, evaluation.score))
        log.info("Judge score %.0f: %s", evaluation.score, evaluation.feedback)
        return evaluation
    except Exception as exc:
        log.warning("Judge failed, report kept without a score: %s", exc)
        return None
