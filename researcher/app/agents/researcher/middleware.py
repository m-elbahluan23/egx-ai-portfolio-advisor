"""Middleware for the research agent: what the model sees, and how much (context engineering).

A Playwright page snapshot is a huge YAML tree, and the agent re-reads every earlier tool
result on each turn, so the cost grows with every page. Here:
  trim_tool_output        keeps only the readable text of each browser result (max RESEARCH_TOOL_MAX_CHARS)
  SummarizationMiddleware shortens the conversation once it gets long
  TodoListMiddleware      gives the agent a write_todos tool to plan its steps (shown on the Research page)
  ModelCallLimitMiddleware stops after 25 model calls
  ModelRetryMiddleware    retries a failed model call, then raises (the run is recorded as failed;
                          the default "continue" would hand the error text to the agent as its answer)
"""

import ast
import json
import re

from langchain.agents.middleware import (
    ModelCallLimitMiddleware, ModelRetryMiddleware, SummarizationMiddleware, TodoListMiddleware, wrap_tool_call,
)
from langchain_core.messages import ToolMessage

from app.core.config import LLM_RETRIES, TOOL_MAX_CHARS
from app.core.llm import get_model
from app.mcp.client.manager import tool_text

NOT_TRIMMED = {"write_todos"}
SNAPSHOT_DROP_ARGS = {"filename", "depth", "boxes"}
MODEL_CALL_LIMIT = 25


def readable_output(output, limit: int = 500) -> str:
    """Turn a Playwright MCP tool result into 'Page title (url): readable text', at most `limit` chars."""
    if isinstance(output, str) and output[:1] in "[{":
        try:
            output = json.loads(output)
        except json.JSONDecodeError:
            try:
                output = ast.literal_eval(output)
            except (ValueError, SyntaxError):
                pass
    if isinstance(output, dict):
        output = [output]
    text = tool_text(output)
    text = re.sub(r"### Ran Playwright code\s*```.*?```", "", text, flags=re.S)
    title = re.search(r"Page Title:\s*(.+)", text)
    url = re.search(r"Page URL:\s*(\S+)", text)
    head = " ".join(x for x in [title.group(1).strip() if title else "", f"({url.group(1)})" if url else ""] if x)
    # The page snapshot is a YAML tree like:
    #   - link "Some headline" [ref=e12]:
    #       - /url: https://...
    #   - paragraph: Some text
    links = re.findall(r'link "([^"\n]{20,})" \[ref=e\d+\][^\n]*\n\s*- /url: (\S+)', text)
    pieces = re.findall(r'"([^"\n]{25,})"', text) + re.findall(r"(?:paragraph|text|heading[^:]*):\s*(.{25,})", text)
    preview = " · ".join(dict.fromkeys(p.strip() for p in pieces))
    if not head and not preview:
        return re.sub(r"\s+", " ", text).strip()[:limit]
    if limit <= 1000:  # short preview for the website's live steps
        return (f"{head}: {preview}" if head and preview else head or preview)[:limit]
    # the model's copy: page text first, then links it can open with browser_navigate
    link_lines = "\n".join(f"- {name} -> {href}" for name, href in dict.fromkeys(links))
    body = f"{head}\n{preview}"[: limit // 2 if link_lines else limit]
    return (f"{body}\nLinks:\n{link_lines}" if link_lines else body)[:limit]


@wrap_tool_call
async def trim_tool_output(request, handler):
    """Replace each browser result with its readable text before the model sees it."""
    call = request.tool_call
    if call["name"] == "browser_snapshot" and SNAPSHOT_DROP_ARGS & set(call["args"]):
        # "filename" saves the page to a file the agent cannot read, and "depth" cuts the page tree off
        # before the article text. Ask for the full page instead; trimming happens below.
        args = {k: v for k, v in call["args"].items() if k not in SNAPSHOT_DROP_ARGS}
        request = request.override(tool_call={**call, "args": args})
    result = await handler(request)
    if isinstance(result, ToolMessage) and request.tool_call["name"] not in NOT_TRIMMED:
        short = readable_output(result.content, TOOL_MAX_CHARS)
        return result.model_copy(update={"content": short})
    return result


def research_middleware() -> list:
    return [
        trim_tool_output,
        SummarizationMiddleware(get_model(), trigger=("tokens", 12000), keep=("messages", 6)),
        TodoListMiddleware(),
        ModelCallLimitMiddleware(run_limit=MODEL_CALL_LIMIT, exit_behavior="end"),
        ModelRetryMiddleware(max_retries=LLM_RETRIES, on_failure="error"),
    ]
