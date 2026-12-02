"""The chat model every agent uses, in one place.

LangChain's init_chat_model picks the provider from the name ("openai:gpt-4.1-mini",
"anthropic:...", "ollama:..."), so switching provider is a .env change (LLM_MODEL),
plus that provider's package and API key. OPENAI_API_KEY is read from the environment.
"""

from functools import lru_cache

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.core.config import LLM_MODEL, LLM_TIMEOUT_SECONDS

# Providers whose chat model takes `timeout` (seconds per request). Others keep their own default.
TIMEOUT_PROVIDERS = {"openai", "azure_openai", "anthropic"}


def model_name(name: str = "") -> str:
    name = name or LLM_MODEL
    return name if ":" in name else f"openai:{name}"


@lru_cache
def get_model(name: str = "") -> BaseChatModel:
    """The chat model `name` ("provider:model"), or LLM_MODEL when empty."""
    name = model_name(name)
    kwargs = {"timeout": LLM_TIMEOUT_SECONDS} if name.split(":", 1)[0] in TIMEOUT_PROVIDERS else {}
    return init_chat_model(name, **kwargs)
