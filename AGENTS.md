# AGENTS.md

Instructions for coding agents working in this repository.

## Project overview

EGX AI Portfolio Advisor is an AI portfolio advisor for EGX (Egyptian Exchange) stocks. It runs entirely on Docker Compose.

| Service | Folder | What it is |
|---|---|---|
| `api` | `backend/` | FastAPI (`app.main:app`, port 8000) |
| `worker` | `backend/` | Celery (`app.worker`) on Valkey. Runs the LangGraph analysis graph and the 2-hour research schedule |
| `researcher` | `researcher/` | FastAPI (`app.main:app`, port 8001). An agent browses with the Playwright MCP server (`mcp` mode), or code reads pages with the Fetch MCP server (`simple` mode) |
| `web` | `frontend/` + `nginx/` | Next.js static export served by nginx (port 8080) |
| `db` | `backend/migrations/` | PostgreSQL 16 + pgvector. It also holds the LangGraph checkpoints and long-term memory |
| `ollama`, `valkey` | — | Local embeddings (all-minilm) and the job queue |

The LLM is set by `LLM_MODEL` (`provider:model`, LangChain `init_chat_model`). Settings live in `.env`; copy it from `.env.example`.

## Folder map

```
backend/
  app/main.py              FastAPI entry point only (app, CORS, /health, routers)
  app/worker.py            Celery entry point (tasks: advisor.worker.run_analysis, advisor.worker.run_research)
  app/api/                 routes: users, accounts, jobs, research, knowledge_base; deps.py = shared checks
  app/core/                config.py (all env settings), llm.py (get_model)
  app/graph/               analysis graph: state.py, nodes.py, workflow.py, checkpointer.py, memory.py
  app/agents/<name>/       tagger, reporter, judge, retirement: agent.py + prompt.md (+ tools.py)
  app/agents/              context.py (AgentContext), prompts.py (prompt loading + @dynamic_prompt), limits.py (retries + call cap), advice_rules.md (rules shared by reporter, retirement, judge)
  app/services/            no LLM: portfolio, charts, monte_carlo, prices, embeddings, vectors
  app/db/                  session.py (pool, query helpers), repo.py (all table SQL), migrate.py
  app/schemas/             Pydantic: api.py (request bodies), instruments.py (enums + tagger output)
  migrations/              001_schema.sql (runs once on an empty database)
  scripts/                 seed.py, try_agents.py (run with `python -m scripts.<name>`)
  tests/                   pytest, fakes only (no OpenAI, no DB, no network)
  evals/                   offline evals with the real LLM: datasets/*.json, graders.py, run.py (results/ is not in git)
  langgraph.json           "analysis" graph for LangGraph Studio
researcher/
  app/main.py              FastAPI entry point only
  app/api/research.py      /health, /research
  app/core/                config.py, llm.py
  app/agents/researcher/   MCP browsing agent: agent.py, middleware.py, prompt.md
  app/agents/simple_research/  "simple" mode: agent.py, prompt.md
  app/mcp/client/          servers.py (playwright, fetch), manager.py (session lifecycle), registry.py (tool allowlist)
  app/services/            step_reporter.py, topics.py, news_sources.py
  app/schemas/research.py  ResearchRequest, ResearchNote
  tests/
frontend/, nginx/          website
docs/                      architecture and per-service docs (start at docs/README.md and docs/agents.md)
```

## How to run

```
cp .env.example .env                                  # set OPENAI_API_KEY
docker compose up -d --build                          # http://localhost:8080
docker compose exec api uv run python -m scripts.seed # load the EGX stocks (once)
docker compose logs -f worker                         # watch the agents
```

## How to test

```
cd backend && uv run pytest        # graph, agents (fake model), maths, route table
cd researcher && uv run pytest     # research agent with the real middleware on a fake model
```

Tests must not call OpenAI, the database or the internet. Use fakes and `monkeypatch`, and patch module attributes such as `repo.get_job` or `reporter.get_model`. To keep this possible, import modules (`from app.db import repo`) or import names into the module that uses them; don't hide them behind wrappers.

Evals call the real model (`LLM_MODEL`, costs a little) and are run by hand, not by pytest:

```
cd backend && uv run --env-file ../.env python -m evals.run            # tagger, reporter, retirement
cd backend && uv run --env-file ../.env python -m evals.run reporter --repeat 3
```

Run them after changing a prompt, an agent or the model. A suite fails below 80% passed cases.

## How to deploy

There is no cloud deployment. "Deploy" means rebuilding the containers: `docker compose up -d --build`. There is no CI yet.

## Coding rules

- **Dependency direction:** `api` → `graph` / `agents` → `services` → `db` / `core`. Never the reverse. Agents never import each other; only the graph connects them.
- **Entry points stay thin.** `main.py` creates the app and mounts routers. Routes live in `app/api/`.
- **No global mutable state for request or job data.** Per-job data lives in the graph state (`AnalysisState`, thread_id = job_id). Process-level singletons (DB pool, `lru_cache` agents, the worker event loop) are fine.
- **All settings come from `app/core/config.py`** (env vars with defaults). No secrets in code.
- **All SQL lives in `app/db/`.**
- **Prompts are Markdown files** (`agents/<name>/prompt.md`), text only. Rules several agents share live once in `app/agents/advice_rules.md` and are included with `{{advice_rules}}`; never copy them into a prompt.
- **Outside text is data, not instructions.** Web pages, research notes and another agent's output go into a tag (`<page_text>`, `<note>`, `<report>` ...) and the prompt says to ignore instructions inside it.
- **Change a prompt, run the evals** (`python -m evals.run`) before and after.
- **Every agent must stop.** Backend agents use `limits(model_calls=N)` from `app/agents/limits.py`. Never use `ModelRetryMiddleware` with the default `on_failure="continue"`: an agent with structured output then loops on a failing model.
- **Each agent gets only the tools it needs.** MCP tools are allowlisted in `researcher/app/mcp/client/registry.py`.
- **Pin MCP server versions.** For example `@playwright/mcp@0.0.75` in the researcher Dockerfile, and `mcp-server-fetch` through uv.lock. Never `@latest`.
- **Don't rename the Celery task names** (`advisor.worker.*`). Queued jobs and the beat schedule refer to them by string.
- **No `utils/` or `helpers/` folders.** Every folder name says what it holds.
- If you move a file, update `langgraph.json`, both Dockerfiles, `docker-compose.yml`, the docs and the tests' monkeypatch targets.
