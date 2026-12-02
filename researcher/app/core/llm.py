"""The researcher's chat model (same LLM_MODEL setting as the backend)."""

from functools import lru_cache

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.core.config import LLM_MODEL, LLM_TIMEOUT_SECONDS

# Providers whose chat model takes `timeout` (seconds per request). Others keep their own default.
TIMEOUT_PROVIDERS = {"openai", "azure_openai", "anthropic"}


def model_name() -> str:
    return LLM_MODEL if ":" in LLM_MODEL else f"openai:{LLM_MODEL}"


@lru_cache
def get_model() -> BaseChatModel:
    name = model_name()
    kwargs = {"timeout": LLM_TIMEOUT_SECONDS} if name.split(":", 1)[0] in TIMEOUT_PROVIDERS else {}
    return init_chat_model(name, **kwargs)
