"""MCP session lifecycle: start a server, hand its tools to the caller, close it afterwards.

Usage (keeps one MCP session, so one browser, open for the whole run):
    async with open_tools("playwright") as tools:
        ...
"""

import logging
from contextlib import asynccontextmanager

from langchain.mcp import MCPAdapter
from langchain_core.tools import BaseTool

from app.mcp.client.servers import SERVERS

log = logging.getLogger(__name__)


@asynccontextmanager
async def open_tools(name: str):
    """Start MCP server `name` and yield its tools; the session stays open inside the block."""
    async with MCPAdapter({"mcpServers": {name: SERVERS[name]()}}) as adapter:
        tools: list[BaseTool] = await adapter.list_tools()
        log.info("MCP %s: %d tools (%s)", name, len(tools), ", ".join(t.name for t in tools))
        yield tools


def tool_text(output) -> str:
    """Text of an MCP tool result (a string, or a list of content blocks)."""
    if isinstance(output, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in output)
    return str(output)
