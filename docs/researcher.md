# `researcher` — web research with Playwright MCP

## Why we use it

The reporter agent gives better reports when it knows recent market news. The researcher:

1. reads Egyptian market news on the internet,
2. asks the LLM to write a short note with dates and sources,
3. saves the note through the api's `/ingest` (it's turned into a vector and stored in `research_docs`),
4. reports every step live, so the **Research page** can show what the agent is doing.

It's a **separate service** because it needs a full browser (Chromium) and Node.js. That makes the image large (about 1–2 GB), and we don't want that weight in the api and worker image.

> بالعربي: MCP هو طريقة standard بتدّي الـ AI agent أدوات (tools). هنا الأداة هي متصفّح حقيقي: الـ agent يقدر يفتح صفحة ويقرا ويضغط على links، وهو اللي بيقرّر يعمل إيه.

## Two research modes (`RESEARCH_MODE`)

| Mode | How it works | Why choose it |
|---|---|---|
| `mcp` (default) | A LangChain agent (`create_agent`) gets ~20 browser tools from the **Playwright MCP server** (`browser_navigate`, `browser_snapshot`, `browser_click`, ...), plans with a todo list and decides which pages to open | Flexible: the agent decides what to read. More LLM calls, and sometimes it opens wrong pages |
| `simple` | Plain code reads Ahram Online through the **Fetch MCP server** and Google News RSS headlines. The LLM only summarises once | Cheaper and more predictable |

You can set it in `.env` for everything, or choose it per run on the Research page.

## Configuration in `docker-compose.yml`

```yaml
researcher:
  build: ./researcher
  env_file: .env
  environment:
    INGEST_URL: http://api:8000/ingest
  ports:
    - "127.0.0.1:8001:8001"
  depends_on:
    - api
```

| Setting | Why |
|---|---|
| `build: ./researcher` | Its own uv project and Dockerfile (browser + Node) |
| `env_file: .env` | Needs `OPENAI_API_KEY`, `LLM_MODEL`, `INGEST_API_KEY`, `RESEARCH_MODE`, `RESEARCH_TOOL_MAX_CHARS`, and the `LANGSMITH_*` settings for tracing |
| `INGEST_URL: http://api:8000/ingest` | Where to save notes. The code also uses the same base address for live steps (`/internal/research-runs/...`) and to look up company names (`/api/instruments`) |
| `ports: 8001:8001` | So you can call `POST /research` or open `/docs` from Windows for testing. The worker calls it as `http://researcher:8001` |
| `depends_on: api` | Notes and steps are sent to the api |

## The Dockerfile ([researcher/Dockerfile](../researcher/Dockerfile))

| Line | Why |
|---|---|
| `FROM python:3.12-slim` + uv | Same base as the backend |
| `apt-get install libatomic1 curl ca-certificates` | `libatomic1` is needed by Playwright's Node program (the build failed without it). `curl` + certificates are used to download Node |
| NodeSource `setup_20.x` + `nodejs` | The Playwright MCP server is a Node.js program |
| `npm install -g @playwright/mcp@0.0.75` | The MCP server. **Pinned version**, so a new release can't break it suddenly |
| `uv sync` then `playwright install --with-deps chromium` | Installs Python packages (LangChain, `mcp-server-fetch`, ...) and downloads Chromium plus the Linux libraries it needs |
| `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright` | A fixed place for the browser, so the MCP server can find and reuse it |
| `CMD uvicorn app.main:app --port 8001` | Runs the FastAPI researcher service |

## Code layout ([researcher/app/](../researcher/app/))

| File | What it does |
|---|---|
| `agents/researcher/agent.py` | The research agent: `create_agent(model, playwright tools, response_format=ResearchNote, middleware)`, and `run()`, which streams its steps |
| `agents/simple_research/agent.py` | The `simple` mode: code calls the Fetch MCP `fetch` tool on fixed pages, then one structured LLM call |
| `mcp/client/` | `servers.py`: the two MCP servers (`playwright`, `fetch`). `manager.py`: `open_tools(name)`, which keeps one MCP session open for a whole run. `registry.py`: the tools each agent may use |
| `agents/researcher/middleware.py` | What the model sees: trimming, summarising, todo list, limits, retries |
| `services/news_sources.py` | Start pages and the Google News RSS search |
| `agents/*/prompt.md` | The prompts, as text files |
| `main.py`, `api/research.py` | FastAPI: `/health`, `/research` |
| `services/step_reporter.py`, `services/topics.py` | The live step reporter; ticker → company name |
| `core/config.py` | Settings from environment variables |

## MCP servers ([researcher/app/mcp/client/](../researcher/app/mcp/client/))

`MCPAdapter` from `langchain.mcp` (beta) starts each server as a child process, talks to it over stdin/stdout,
and turns its tools into LangChain tools. The session stays open for the whole run, so the browser keeps its page between tool calls.

The Playwright server offers 23 tools; the agent gets only the 8 a reader needs (`BROWSER_TOOLS` in `mcp/client/registry.py`: navigate, back, snapshot, click, type, press key, wait, tabs). Every tool's schema is sent with every model call, so fewer tools cost fewer tokens, and some tools (`browser_drop`) have schemas that OpenAI's strict mode rejects.

**Playwright** flags:

| Flag | Why |
|---|---|
| `--headless` | No window. There's no screen inside a container |
| `--isolated` | A fresh browser profile every run, so no old cookies or logins |
| `--no-sandbox` | Chromium's sandbox doesn't work as root inside Docker |
| `--ignore-https-errors` | Some news sites have certificate problems. We only read, so this is acceptable here |
| `--user-agent` (normal Chrome) | Some sites block "headless" browsers |
| `--executable-path` | Reuse the Chromium already in `/ms-playwright` instead of downloading a second one |
| `--no-zygote`, `--disable-gpu`, `--disable-dev-shm-usage` | Keep Chromium stable in a container: no GPU, and `/dev/shm` is small in Docker |

**Fetch** (`python -m mcp_server_fetch`, the official server): reads one URL and returns it as Markdown.
It keeps its default user agent (`ModelContextProtocol/1.0 ...`) and **respects robots.txt**. Google News does not allow
automated agents in its robots.txt, so the headline search in `simple` mode is a plain HTTP request instead
(the same as before), and Fetch MCP reads the news pages.

## Middleware: keeping the context small ([researcher/app/agents/researcher/middleware.py](../researcher/app/agents/researcher/middleware.py))

| Middleware | Why |
|---|---|
| `trim_tool_output` (`@wrap_tool_call`) | A page snapshot is a huge tree (about 57,000 characters for Ahram's Business page), and the agent re-reads every earlier result on each turn. Each result is cut to the page title, readable text and its links (`headline -> url`), at most `RESEARCH_TOOL_MAX_CHARS` (4000) characters. It also removes `filename` and `depth` from `browser_snapshot` calls: `filename` saves the page to a file the agent can't read, and `depth` cuts the tree off before the article text |
| `SummarizationMiddleware` | Once the conversation passes ~12,000 tokens, older messages are replaced by a summary (the last 6 are kept) |
| `TodoListMiddleware` | Gives the agent a `write_todos` tool. It writes a short plan first and ticks steps off; the Research page shows the plan live |
| `ModelCallLimitMiddleware(run_limit=25)` | Stops the agent if it loops too long, which protects your costs |
| `ModelRetryMiddleware` | Retries a failed model call (rate limits, network) |

## Live steps on the Research page

- `agent.astream(..., stream_mode="updates")` gives an update after every model call and every tool call.
- Tool calls become `tool_call` steps, tool results `tool_result` steps, and a `write_todos` call a `todos` step with the plan.
- `StepReporter` sends each one to the api (`/internal/research-runs/{id}/steps`).
- The website polls the run and shows the steps, with the latest plan pinned above them.

If reporting a step fails, the research continues: the live view must never break the real work.

If the agent stops without its structured note (the call limit, or a plain-text last answer), one extra structured
call writes the note from the pages it already read, so the browsing isn't wasted.

## Rules that make results better

| Rule | Why |
|---|---|
| Ticker → company name (from `/api/instruments`) | The LLM used to guess wrong companies from short tickers like `COMI` |
| Start page = Google News RSS for `"<company> Egypt when:90d"` | Gives the agent a good first page with only recent news (last 90 days) |
| `has_useful_content` in the output | If nothing useful was found, the note isn't saved, so the knowledge base stays clean |
| Dates on facts + exact currency in the prompt | Stops old news and mixing EGP and USD |
