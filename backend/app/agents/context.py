"""Runtime context: data handed to an agent for one run, outside its messages and state.

Agents are created with context_schema=AgentContext and called with
agent.ainvoke(..., context=AgentContext(...)). The dynamic prompt middleware
(agents/prompts.py) reads it to build the system prompt.
"""

from dataclasses import dataclass


@dataclass
class AgentContext:
    language: str = "en"         # "en" or "ar": the language reports are written in
    profile: dict | None = None  # the user's row (start-up answers and targets)
    job_id: str | None = None
    previous: dict | None = None  # the last analysis from long-term memory (graph/memory.py)
