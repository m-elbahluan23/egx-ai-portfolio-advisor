"""Live step reporting: each research step is sent to the backend API so the Research page can show it."""

import logging
import re
from datetime import datetime, timezone

import httpx

from app.core.config import API_URL, INGEST_API_KEY

log = logging.getLogger("researcher")


def _short(text: str, limit: int = 600) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text if len(text) <= limit else text[:limit] + " …"


class StepReporter:
    """Sends each step to the API so the Research page can show it. Does nothing without a run_id."""

    def __init__(self, run_id: str | None):
        self.run_id = run_id
        self.client = httpx.AsyncClient(timeout=10, headers={"x-api-key": INGEST_API_KEY})

    async def step(self, kind: str, title: str, detail: str = "", tool: str | None = None, **extra) -> None:
        log.info("[step] %s %s %s", kind, tool or "", _short(detail, 160))
        if not self.run_id:
            return
        payload = {"kind": kind, "tool": tool, "title": title, "detail": _short(detail),
                   "at": datetime.now(timezone.utc).isoformat(), **extra}
        try:
            await self.client.post(f"{API_URL}/internal/research-runs/{self.run_id}/steps", json=payload)
        except Exception as exc:  # the research itself must not fail because of the live view
            log.warning("Could not report step: %s", exc)

    async def finish(self, status: str, result: dict | None = None, error: str | None = None) -> None:
        if self.run_id:
            try:
                await self.client.post(f"{API_URL}/internal/research-runs/{self.run_id}/finish",
                                       json={"status": status, "result": result, "error": error})
            except Exception as exc:
                log.warning("Could not finish run: %s", exc)
        await self.client.aclose()


def describe_tool_call(name: str, args: dict) -> str:
    """A readable one-line description of a browser tool call."""
    if "url" in args:
        return args["url"]
    if "element" in args:
        return args["element"]
    if "text" in args:
        return f'"{args["text"]}"'
    return ", ".join(f"{k}={v}" for k, v in args.items()) if args else ""
