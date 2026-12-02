# How the agent code is organised

The agents use **LangChain v1** (`create_agent`, middleware, MCP adapters) and **LangGraph**
(the analysis workflow, checkpoints, long-term memory). The layout follows LangGraph's recommended
application structure: one package with the graph, its state, nodes and tools, plus a `langgraph.json`.

## The backend (`backend/`)

```
backend/
├── langgraph.json                 # registers the "analysis" graph for LangGraph Studio (`langgraph dev`)
├── migrations/001_schema.sql      # the tables; PostgreSQL runs it once, on an empty database
├── scripts/                       # seed.py (EGX stocks), try_agents.py (run each agent once)
├── tests/                         # pytest, no OpenAI calls
├── evals/                         # offline evals with the real LLM: datasets/, graders.py, run.py
└── app/
    ├── main.py                    # FastAPI entry point: creates the app, mounts the routers
    ├── worker.py                  # Celery entry point: the job queue and the 2-hour research schedule
    ├── api/                       # HTTP routes: users, accounts, jobs, research, knowledge_base, deps
    ├── core/                      # config.py (settings from .env), llm.py (get_model from LLM_MODEL)
    ├── graph/
    │   ├── state.py               # AnalysisState: the data flowing through the graph
    │   ├── nodes.py               # one function per step (start, recall, tag, prices, report, judge, ...)
    │   ├── workflow.py            # wiring: edges, the parallel branches, the report <-> judge loop
    │   ├── checkpointer.py        # Postgres checkpointer + store (resume after a crash, long-term memory)
    │   └── memory.py              # long-term memory: the last analysis, in the LangGraph store
    ├── agents/
    │   ├── <name>/                # tagger, reporter, judge, retirement: agent.py + prompt.md (+ tools.py)
    │   ├── context.py             # AgentContext: runtime context passed to each agent call
    │   ├── limits.py              # retries + model call cap every agent uses, so a failing model always stops
    │   ├── advice_rules.md        # rules shared by reporter, retirement and judge ({{advice_rules}} in their prompts)
    │   └── prompts.py             # load_prompt(), language_rule(), @dynamic_prompt system prompts
    ├── services/                  # plain Python, no LLM: portfolio maths, charts, Monte Carlo,
    │                              #   prices (yfinance), embeddings (Ollama), vectors (pgvector)
    ├── db/                        # session.py (pool + queries), repo.py (all table SQL), migrate.py
    └── schemas/                   # Pydantic: api.py (request bodies), instruments.py (enums + tagger output)
```

## The researcher (`researcher/`)

```
researcher/
├── tests/
└── app/
    ├── main.py                    # FastAPI entry point
    ├── api/research.py            # /health, /research: runs the mcp or simple mode and saves the note
    ├── core/                      # config.py (settings from env), llm.py
    ├── agents/
    │   ├── researcher/            # the research agent: agent.py (create_agent + Playwright MCP tools),
    │   │                          #   middleware.py (trim, summarise, todo list, limits), prompt.md
    │   ├── simple_research/       # "simple" mode: code + Fetch MCP + one LLM call; agent.py, prompt.md
    │   └── prompts.py             # load_prompt()
    ├── mcp/client/
    │   ├── servers.py             # the external MCP servers (playwright, fetch)
    │   ├── manager.py             # open_tools(): one MCP session for a whole run
    │   └── registry.py            # allowlist: the MCP tools each agent may use (BROWSER_TOOLS)
    ├── services/                  # step_reporter.py (live steps), topics.py (ticker -> company), news_sources.py
    └── schemas/research.py        # ResearchRequest, ResearchNote
```

## The rules

Dependency direction: `api` -> `graph` / `agents` -> `services` -> `db` / `core`. Never the reverse.

| Folder | Holds | Does not hold |
|---|---|---|
| `api/` | **HTTP routes**: check the request, call a repo function or queue a job | Business logic or LLM calls |
| `graph/` | **Workflow**: what runs, in which order, what runs in parallel, loops; plus its persistence and long-term memory | LLM calls or SQL |
| `agents/<name>/` | **One LLM worker per folder**: its `create_agent(...)`, a small function that calls it, its prompt (text only, Markdown) and its own tools | Other agents. Agents never import each other; only the graph connects them |
| `agents/prompts.py` | **What the model sees**: prompt loading and building from the runtime context | Business logic |
| `agents/context.py` | **Runtime context**: data for one run (language, profile, previous analysis) | Anything that should be saved |
| `mcp/client/` | **Outside tool servers** (MCP), the session lifecycle, and the per-agent tool allowlist | |
| `services/` | **Logic without an LLM**, easy to test | Anything that calls a model |
| `db/` | **All SQL** | |

More rules:

- **Nodes stay small.** A node reads the state, calls one agent or one service function, and returns only the keys it changes.
- **A node's errors stay in its branch.** The report, charts and retirement nodes catch their own errors and add them to
  `errors`, so one failing branch doesn't stop the others.
- **Tool or node?** If the step must always happen, it's a node (prices, charts). If the LLM should decide whether and how,
  it's a tool (searching research notes, browsing).
- **Context engineering:** keep what the model sees small and relevant. Prompts are built from the runtime context at call time,
  browser pages are trimmed before the model reads them, long conversations are summarised, and each agent has call limits.
- **Every agent stops.** Each backend agent gets `limits(model_calls=N)` from `agents/limits.py`: a failed model call
  is retried `LLM_RETRIES` times, then raised (never `on_failure="continue"`: an agent with structured output
  would call the model again and again), and the run raises after N model calls. Each request also has
  `LLM_TIMEOUT_SECONDS`. The caller decides the fallback: no judge score, the tagger's safe default, or an error in
  `errors`.
- **Prompts:** one copy of each shared rule (`advice_rules.md`). Outside text (web pages, research notes, the report
  the judge checks) is put in tags and the prompt says it is data, not instructions (prompt injection). The judge can
  run on another model (`JUDGE_MODEL`), since an LLM judge tends to prefer its own model's answers. Short examples
  in the prompts show the wanted style.
- **Evals, not only tests.** `tests/` checks the plumbing with fake models. `evals/` checks the answers with the real
  model: fixed cases in `evals/datasets/`, plain checks in `graders.py`, and the judge agent as an LLM grader.
  Run `python -m evals.run` after changing a prompt, an agent or `LLM_MODEL`, and compare with the last result in
  `evals/results/`. When a real analysis goes wrong, add it as a new case.
- **Skills** (Agent Skills, `SKILL.md` folders) are not used. If added later, they would go in
  `researcher/app/skills/<name>/SKILL.md` and need `create_deep_agent` from the `deepagents` package.

## Which LangChain / LangGraph features are used where

| Feature | Where |
|---|---|
| `create_agent` | every agent: `backend/app/agents/*/agent.py`, `researcher/app/agents/researcher/agent.py` |
| Structured output (`response_format`) | tagger (`InstrumentClassification`), judge (`Evaluation`), researcher (`ResearchNote`) |
| `@tool` | `search_research_notes` (reporter) |
| MCP (`langchain.mcp.MCPAdapter`) | Playwright (research agent), Fetch (`simple` mode) |
| `@dynamic_prompt` + `context_schema` | reporter, judge, retirement |
| `ToolCallLimitMiddleware` / `ModelCallLimitMiddleware` | reporter (2 searches) / researcher (25 model calls) |
| `ModelRetryMiddleware` (`on_failure="error"`) | every agent (backend: through `agents/limits.py`) |
| `@wrap_tool_call`, `SummarizationMiddleware`, `TodoListMiddleware` | researcher |
| `StateGraph`, parallel branches, conditional loop, `RetryPolicy` | `graph/workflow.py` |
| `AsyncPostgresSaver` (checkpoints) + `AsyncPostgresStore` (memory) | `graph/checkpointer.py`, `graph/memory.py` |
| LangSmith tracing | everything, when `LANGSMITH_TRACING=true` |
