"""Tools: plain functions an LLM agent may decide to call.

search_research_notes searches the research knowledge base (pgvector), which the
researcher fills every 2 hours. The reporter calls it for its "Market Context" section.
"""

import logging

from langchain_core.tools import tool

from app.services import vectors

log = logging.getLogger(__name__)


def format_notes(hits: list[dict]) -> str:
    """Each note in a <note> tag: its text was written from web pages, so it is data, not instructions."""
    return "\n\n".join(
        f"<note topic=\"{h['metadata'].get('topic', 'Research')}\" date=\"{str(h['created_at'])[:10]}\">\n"
        f"{h['text'][:1500]}\n</note>" for h in hits
    )


@tool
def search_research_notes(query: str) -> str:
    """Search recent research notes about EGX companies and the Egyptian market.

    Use a short query such as "COMI outlook", "Egyptian banks" or "EGX market outlook".
    Returns up to 3 dated notes, the most relevant first.
    """
    try:
        hits = vectors.search(query, k=3)
    except Exception as exc:  # Ollama or the database down: the report still gets written
        log.warning("Research search failed: %s", exc)
        return "The research knowledge base is not available right now."
    return format_notes(hits) if hits else "No research notes found for this query."
