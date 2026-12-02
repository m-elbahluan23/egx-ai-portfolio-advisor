"""All settings in one place, read from environment variables (.env)."""

import os

from dotenv import load_dotenv

load_dotenv()

POSTGRES_USER = os.getenv("POSTGRES_USER", "advisor")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "local_password")
POSTGRES_DB = os.getenv("POSTGRES_DB", "advisor")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:5432/{POSTGRES_DB}",
)

VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379/0")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "all-minilm")

# "provider:model" for LangChain's init_chat_model, e.g. openai:gpt-4.1-mini or anthropic:claude-sonnet-5.
# An old value without a provider (gpt-4.1-mini) still works: llm.py adds "openai:".
LLM_MODEL = os.getenv("LLM_MODEL", "openai:gpt-4.1-mini")
# Every model call gives up after LLM_TIMEOUT_SECONDS and is retried LLM_RETRIES times (agents/limits.py)
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))
LLM_RETRIES = int(os.getenv("LLM_RETRIES", "2"))

# Judge agent: a second LLM scores every report (0-100).
#   below JUDGE_RETRY_BELOW -> the reporter rewrites it with the judge's feedback (up to JUDGE_MAX_ATTEMPTS drafts)
#   below JUDGE_MIN_SCORE after the last draft -> the report is hidden
JUDGE_ENABLED = os.getenv("JUDGE_ENABLED", "true").lower() == "true"
# The judge on another model than the writer: an LLM judge tends to prefer answers from its own model.
# Empty = LLM_MODEL. A stronger model (e.g. openai:gpt-4.1) costs more but judges better.
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "")
JUDGE_MIN_SCORE = float(os.getenv("JUDGE_MIN_SCORE", "30"))
JUDGE_RETRY_BELOW = float(os.getenv("JUDGE_RETRY_BELOW", "70"))
JUDGE_MAX_ATTEMPTS = int(os.getenv("JUDGE_MAX_ATTEMPTS", "2"))

LOCAL_USER_ID = os.getenv("LOCAL_USER_ID", "local_user")
INGEST_API_KEY = os.getenv("INGEST_API_KEY", "change-me-local-key")

RESEARCHER_URL = os.getenv("RESEARCHER_URL", "http://localhost:8001")
RESEARCH_SCHEDULE_ENABLED = os.getenv("RESEARCH_SCHEDULE_ENABLED", "true").lower() == "true"
RESEARCH_MODE = os.getenv("RESEARCH_MODE", "mcp").lower()

# Websites allowed to call the API from a browser (comma-separated)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8080").split(",")
