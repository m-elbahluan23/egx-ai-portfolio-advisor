"""The researcher's settings, read from environment variables (docker-compose passes .env)."""

import os

# "provider:model" for LangChain's init_chat_model (same LLM_MODEL setting as the backend)
LLM_MODEL = os.getenv("LLM_MODEL", "openai:gpt-4.1-mini")
# Every model call gives up after LLM_TIMEOUT_SECONDS and is retried LLM_RETRIES times
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))
LLM_RETRIES = int(os.getenv("LLM_RETRIES", "2"))

# "mcp" (the agent browses with Playwright) or "simple" (code reads fixed pages, the LLM summarises)
RESEARCH_MODE = os.getenv("RESEARCH_MODE", "mcp").lower()

# The backend API: notes are saved through /ingest, live steps go to /internal/research-runs/...
INGEST_URL = os.getenv("INGEST_URL", "http://localhost:8000/ingest")
INGEST_API_KEY = os.getenv("INGEST_API_KEY", "change-me-local-key")
API_URL = INGEST_URL.rsplit("/ingest", 1)[0]

# The research agent sees at most this many characters of each browser page
TOOL_MAX_CHARS = int(os.getenv("RESEARCH_TOOL_MAX_CHARS", "4000"))

# Browser user agent for the Playwright MCP server and the Google News request
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)
