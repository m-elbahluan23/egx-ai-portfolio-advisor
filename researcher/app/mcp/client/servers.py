"""External MCP servers the researcher starts (each as a local stdio process).

  playwright  a real headless browser (browser_navigate, browser_snapshot, browser_click, ...)
              used by the research agent; it decides which pages to open.
              Version pinned in the Dockerfile (@playwright/mcp@0.0.75).
"""

import glob
import json
import logging
import os
import tempfile

from app.core.config import USER_AGENT

log = logging.getLogger(__name__)

# Reuse the Chromium that the Python Playwright package installed in the Docker image
CHROME_GLOB = "/ms-playwright/chromium-*/chrome-linux*/chrome"


def playwright_server() -> dict:
    args = ["--headless", "--isolated", "--no-sandbox", "--ignore-https-errors", "--user-agent", USER_AGENT]
    chrome = sorted(glob.glob(CHROME_GLOB))
    if chrome:
        args += ["--executable-path", chrome[-1]]
        log.info("Playwright MCP uses Chromium at %s", chrome[-1])
    else:
        log.warning("No Chromium found at %s; Playwright MCP will try its own browser", CHROME_GLOB)

    # Extra Chromium flags that keep it stable inside a container
    config = {"browser": {"launchOptions": {"args": ["--no-zygote", "--disable-gpu", "--disable-dev-shm-usage"]}}}
    config_path = os.path.join(tempfile.gettempdir(), "playwright-mcp.config.json")
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f)
    return {"command": "playwright-mcp", "args": args + ["--config", config_path]}


SERVERS = {"playwright": playwright_server}
