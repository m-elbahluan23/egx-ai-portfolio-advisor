"""Where the research agent starts: Egypt news pages and the Google News RSS search."""

from urllib.parse import quote_plus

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

