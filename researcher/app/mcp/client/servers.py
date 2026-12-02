"""External MCP servers the researcher starts (each as a local stdio process).

  playwright  a real headless browser (browser_navigate, browser_snapshot, browser_click, ...)
              used by the research agent in "mcp" mode; it decides which pages to open.
              Version pinned in the Dockerfile (@playwright/mcp@0.0.75).
  fetch       the official Fetch MCP server: reads one URL as Markdown. Used by plain code in
              "simple" mode. It respects robots.txt. Version pinned in uv.lock.
"""

import glob
import json
import logging
import os
import sys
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


def fetch_server() -> dict:
    # Default user agent ("ModelContextProtocol/1.0 ...") and robots.txt checks stay on
    return {"command": sys.executable, "args": ["-m", "mcp_server_fetch"]}


SERVERS = {"playwright": playwright_server, "fetch": fetch_server}
