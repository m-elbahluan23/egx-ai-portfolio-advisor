"""Allowlist: which MCP tools each agent may use. An agent gets only the tools listed here."""

# Only the browser tools a reader needs. Fewer tool schemas = fewer tokens on every model call,
# and some Playwright tools (e.g. browser_drop) have schemas OpenAI's strict mode rejects.
BROWSER_TOOLS = {
    "browser_navigate", "browser_navigate_back", "browser_snapshot", "browser_click",
    "browser_type", "browser_press_key", "browser_wait_for", "browser_tabs",
}
