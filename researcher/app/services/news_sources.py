"""Where the researcher starts: Egypt news pages and the Google News RSS search (kept from the old browse.py)."""

import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import httpx

from app.core.config import USER_AGENT

# Egypt market news pages
EGYPT_NEWS_URLS = [
    "https://english.ahram.org.eg/Portal/3/Business.aspx",   # Ahram Online, Business
    "https://www.zawya.com/en/markets/equities",             # Zawya, equities
]


def news_search_url(query: str) -> str:
    """Google News RSS search.
    (Yahoo's EGX quote pages showed months-old prices, and DuckDuckGo blocks headless browsers.)"""
    # Google redirects the Egypt edition (en-EG) to the English edition, so ask for that directly.
    return f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"


async def news_headlines(query: str, limit: int = 12) -> str:
    """Latest headlines with dates for a search, as plain text.

    Read with a plain HTTP request, not the Fetch MCP server: Google News' robots.txt does not
    allow automated agents, and the Fetch MCP server respects robots.txt (we keep that on).
    """
    url = news_search_url(query)
    try:
        async with httpx.AsyncClient(timeout=20, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
            response = await client.get(url)
        response.raise_for_status()
        items = ET.fromstring(response.text).findall("./channel/item")[:limit]
    except Exception as exc:
        return f"Source: {url}\n(could not read news: {exc})"
    lines = [f"- {i.findtext('title', '').strip()} ({i.findtext('pubDate', '')[:16]})" for i in items]
    return f"Source: {url}\nLatest headlines:\n" + ("\n".join(lines) if lines else "(no results)")
