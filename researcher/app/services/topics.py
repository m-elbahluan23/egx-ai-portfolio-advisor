"""Turn a research topic (free text or an EGX ticker) into the subject and the news search query."""

import logging
import re

import httpx

from app.core.config import API_URL

log = logging.getLogger("researcher")


def company_name(topic: str) -> str | None:
    """If the topic is an EGX ticker we know (e.g. COMI), return its company name."""
    if not re.fullmatch(r"[A-Za-z]{3,5}", topic.strip()):
        return None
    try:
        for inst in httpx.get(f"{API_URL}/api/instruments", timeout=10).json():
            if inst["symbol"] == topic.strip().upper() and inst["name"] != inst["symbol"]:
                return inst["name"]
    except Exception as exc:
        log.warning("Could not look up %s: %s", topic, exc)
    return None


def subject_for(topic: str | None) -> tuple[str, str | None]:
    """(text for the prompt, search query) for a topic."""
    if topic is None:
        return "(none - pick one)", None
    name = company_name(topic)
    subject = f"{topic.upper()} ({name}), listed on the EGX" if name else topic
    return subject, f"{name or topic} Egypt when:90d"  # when:90d = only news from the last 90 days
