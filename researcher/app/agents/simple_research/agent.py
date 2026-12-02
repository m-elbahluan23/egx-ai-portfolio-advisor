"""The "simple" research mode: plain code decides what to read, the LLM only summarises.

Pages are read through the Fetch MCP server (called directly by code, not by an agent),
headlines through the Google News RSS feed. Then one structured LLM call writes the note.
"""

from collections.abc import Awaitable, Callable

from langchain_core.messages import HumanMessage, SystemMessage

from app.core.llm import get_model
from app.mcp.client.manager import open_tools, tool_text
from app.agents.prompts import load_prompt
from app.schemas.research import ResearchNote
from app.services.news_sources import EGYPT_NEWS_URLS, news_headlines, news_search_url

PAGE_MAX_CHARS = 8000

Step = Callable[..., Awaitable[None]]


async def read_pages(urls: list[str], step: Step) -> str:
    texts = []
    async with open_tools("fetch") as tools:
        fetch = next(t for t in tools if t.name == "fetch")
        for url in urls:
            await step("tool_call", "fetch", url, tool="fetch")
            try:
                text = tool_text(await fetch.ainvoke({"url": url, "max_length": PAGE_MAX_CHARS}))
            except Exception as exc:
                text = f"(could not read page: {exc})"
            await step("tool_result", "What the code read", text[:500])
            texts.append(f"Source: {url}\n{text}")
    return "\n\n".join(texts)


async def run(subject: str, query: str | None, step: Step) -> tuple[ResearchNote, list[str]]:
    if query is None:
        sources = EGYPT_NEWS_URLS
        page_text = await read_pages(sources, step)
    else:
        sources = [news_search_url(query), EGYPT_NEWS_URLS[0]]
        await step("code", "Read news headlines (plain Python)", sources[0])
        page_text = await news_headlines(query)
        await step("result", "Headlines", page_text)
        page_text += "\n\n" + await read_pages([EGYPT_NEWS_URLS[0]], step)
    await step("llm", "AI writes the summary", f"{len(page_text):,} characters of page text")
    model = get_model().with_structured_output(ResearchNote)
    note = await model.ainvoke([SystemMessage(load_prompt("simple_research")),
                                HumanMessage(f"Topic: {subject}\n\n<page_text>\n{page_text}\n</page_text>")])
    return note, sources
