"""Limits every agent runs with, so a failing or looping model always stops.

    retry      a failed model call is tried again LLM_RETRIES times (1 s, then 2 s apart).
               If it still fails, the error is raised (on_failure="error"). The caller then
               falls back: the judge returns no score, the tagger uses a safe default, and
               the report and retirement branches record an error.
    call cap   at most `model_calls` model calls in one agent run, then an error is raised.
               This catches loops where the model keeps answering without finishing.

Without on_failure="error", ModelRetryMiddleware returns the error as a normal AI message.
An agent with structured output (judge, tagger) never gets its answer from that message,
so it called the model again and again until the job's visibility timeout (seen with
OpenAI 429 "no credits").
"""

from langchain.agents.middleware import ModelCallLimitMiddleware, ModelRetryMiddleware

from app.core.config import LLM_RETRIES

RETRY_DELAY = 1.0  # seconds before the first retry, doubled after each one (tests set 0)


def limits(model_calls: int) -> list:
    return [
        ModelCallLimitMiddleware(run_limit=model_calls, exit_behavior="error"),
        ModelRetryMiddleware(max_retries=LLM_RETRIES, on_failure="error", initial_delay=RETRY_DELAY),
    ]
