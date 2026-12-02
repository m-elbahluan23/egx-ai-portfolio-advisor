"""Turn text into 384 numbers with Ollama's all-minilm model, on the CPU.

Runs locally on the CPU. Nothing is sent to OpenAI.
"""

import httpx

from app.core.config import EMBED_MODEL, OLLAMA_URL


def embed(text: str) -> list[float]:
    response = httpx.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": text},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["embeddings"][0]
