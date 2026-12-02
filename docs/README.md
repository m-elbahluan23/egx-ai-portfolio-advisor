# Services

The app runs as 8 Docker containers, started with one command:

```
docker compose up -d --build
```

Each file below explains one service: **why we use it**, **what configuration it needs**, and **why each setting is there**.

| Service | File | Job in one line |
|---|---|---|
| `db` | [db.md](db.md) | Stores all data and the research vectors |
| `valkey` | [valkey.md](valkey.md) | Holds the queue of jobs waiting for the worker |
| `ollama` + `ollama-pull` | [ollama.md](ollama.md) | Turns text into vectors (embeddings) on your CPU |
| `api` | [api.md](api.md) | The backend the website talks to |
| `worker` | [worker.md](worker.md) | Runs the AI analysis (a LangGraph graph) in the background + the 2-hour schedule |
| `researcher` | [researcher.md](researcher.md) | Reads Egyptian market news with a real browser (Playwright MCP) |
| `web` | [web.md](web.md) | Serves the website and forwards `/api` |

## How they talk to each other

```
Browser ──► web (Nginx :8080) ──/api──► api (FastAPI :8000) ──► db (PostgreSQL + pgvector)
                                          │
                                          ├─ puts job ──► valkey (queue) ──► worker (Celery)
                                          │                                    ├─► OpenAI (LLM)
                                          │                                    ├─► db
                                          │                                    └─► researcher
                                          └─ /ingest ◄── researcher (Playwright MCP) ──► internet
                                                │
                                                └─► ollama (embeddings) ──► db (vectors)
```

## Shared configuration: the `.env` file

All services read the same `.env` file (copy it from `.env.example`).

| Variable | Used by | Why |
|---|---|---|
| `OPENAI_API_KEY` | worker, researcher | The LLM runs on OpenAI (no GPU needed). Keep it secret, never commit it |
| `LLM_MODEL` | worker, researcher | Which model the agents use, as `provider:model` (default `openai:gpt-4.1-mini`). A "mini" model is cheap and good enough |
| `JUDGE_ENABLED` / `JUDGE_RETRY_BELOW` / `JUDGE_MAX_ATTEMPTS` / `JUDGE_MIN_SCORE` | worker | The judge agent scores each report (0-100). Below 70 the reporter rewrites it (at most 2 drafts); a final score below 30 hides it. `false` saves one or two LLM calls per analysis |
| `LANGSMITH_TRACING` / `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` | worker, researcher | Optional tracing of every graph step and agent call in LangSmith (cloud). Off unless `LANGSMITH_TRACING=true` |
| `RESEARCH_TOOL_MAX_CHARS` | researcher | How much of each browser page the research agent sees (default 4000). Smaller = cheaper |
| `EMBED_MODEL` | ollama-pull, api | Which local embedding model to download and use (`all-minilm`) |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | db, api, worker | Login details for the database |
| `LOCAL_USER_ID` | api, worker | There is no login, so all data belongs to this one user |
| `INGEST_API_KEY` | api, researcher | A shared secret so only the researcher can save research notes |
| `RESEARCH_SCHEDULE_ENABLED` | worker | Turn the 2-hour automatic research on or off (it costs OpenAI money) |
| `RESEARCH_MODE` | researcher, worker | `mcp` = the agent browses by itself; `simple` = fixed pages, cheaper |

## Things that are the same for every service

- **Service names are hostnames.** Inside Docker, containers find each other by service name: `db`, `valkey`, `ollama`, `api`, `researcher`. That's why `POSTGRES_HOST: db` works.
  > بالعربي: كل container بيكلم التاني باسم الـ service، مش بـ localhost. الـ localhost جوه أي container معناه الـ container نفسه بس.
- **`ports: "127.0.0.1:A:B"`** means port A on your computer → port B inside the container. You only need it to open the service from Windows (browser, tools). Containers talk to each other without it.
  The `127.0.0.1:` part means **only your own computer** can connect. Without it, Docker listens on every network card, so other devices on the same Wi-Fi could reach the database, the queue and the API, and several of those have no password or key (`/search`, `/api/research`, Valkey, Ollama). Keep it unless you really mean to share a service.
- **`healthcheck` + `depends_on: condition: service_healthy`** means "don't start me until that service is really ready", not just started.
- **Volumes** (`db_data`, `ollama_data`) keep data when containers stop. `docker compose down` keeps them; `docker compose down -v` deletes them.
