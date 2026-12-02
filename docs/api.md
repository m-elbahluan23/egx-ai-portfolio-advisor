# `api` — the FastAPI backend

## Why we use it

The website can't talk to the database directly. It needs a backend that:

- reads and saves the user's profile, accounts and positions,
- starts analysis jobs (puts them on the queue),
- starts research runs and returns their live steps,
- saves research notes as vectors (`/ingest`) and searches them (`/search`).

It's one **FastAPI** app in one container. FastAPI is fast, async, validates requests with Pydantic, and gives you free interactive docs at `http://localhost:8000/docs`.

## Configuration in `docker-compose.yml`

```yaml
api:
  build: ./backend
  env_file: .env
  environment:
    POSTGRES_HOST: db
    VALKEY_URL: redis://valkey:6379/0
    OLLAMA_URL: http://ollama:11434
    RESEARCHER_URL: http://researcher:8001
  ports:
    - "127.0.0.1:8000:8000"
  depends_on:
    db:     { condition: service_healthy }
    valkey: { condition: service_healthy }
```

| Setting | Why |
|---|---|
| `build: ./backend` | Built from our own code. The **same image** is used by the worker, so both share the same code (repo, agents, config) |
| `env_file: .env` | Loads all shared settings (DB login, keys, model names) |
| `POSTGRES_HOST: db` | Inside Docker the database is at `db`, not `localhost` |
| `VALKEY_URL` | Where to put analysis jobs |
| `OLLAMA_URL` | Where to get embeddings for `/ingest` and `/search` |
| `RESEARCHER_URL` | Not used by the api itself. It's here because the api and worker share one environment block, and the **worker** uses it to call the researcher. `/api/research` only puts a `run_research` job on the queue |
| `ports: 8000:8000` | Opens `/docs` from Windows, and the Next.js dev server (port 3000) calls it directly |
| `depends_on ... service_healthy` | The api runs DB migrations at startup, so the database must be ready first |

> بالعربي: الـ `environment` في compose بيكتب فوق القيم اللي في `.env`. علشان كده `.env` فيه القيم العامة، و compose بيحط عناوين الـ containers الصح.

## The Dockerfile ([backend/Dockerfile](../backend/Dockerfile))

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-install-project
COPY . .
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Line | Why |
|---|---|
| `python:3.12-slim` | Small Python image |
| Copy `uv` from its image | The project uses uv for all Python. This is the official fast way to get it |
| `UV_PROJECT_ENVIRONMENT=/opt/venv` | Puts the virtual env outside `/app`, so `COPY . .` doesn't overwrite it |
| `PYTHONUNBUFFERED=1` | Logs appear right away in `docker compose logs` |
| Copy `pyproject.toml` first, then `uv sync`, then copy the code | **Docker layer cache**: packages are re-installed only when `pyproject.toml` changes, not on every code change, so rebuilds are fast |
| `--host 0.0.0.0` | Listen on all network cards. With the default `127.0.0.1`, other containers and Windows couldn't reach it |

> بالعربي: Docker بيحفظ كل خطوة كـ layer. لو الملف ما اتغيّرش، بيستخدم النسخة المحفوظة ومش بيعيد التثبيت.

## Main endpoints

| Endpoint | Why |
|---|---|
| `GET/PUT /api/user`, `POST /api/onboarding` | The start-up questions (age, retirement age, goals, risk, language). No login, so every request uses `LOCAL_USER_ID` |
| `/api/accounts`, `/api/positions`, `/api/instruments` | Portfolio data (CRUD) |
| `POST /api/analyze` | Creates a job, then `run_analysis.delay(job_id)` puts it on the queue |
| `GET /api/jobs/{id}` | The website polls this until the job is `completed` |
| `POST /api/research`, `GET /api/research-runs/{id}` | Start a research run and read its live steps |
| `POST /ingest` (needs `x-api-key`) | The researcher saves a note: text → embedding → `research_docs` |
| `POST /search` | Find notes by meaning (vector search) |
| `/internal/research-runs/{id}/steps` and `/finish` (need `x-api-key`) | The researcher reports each live step here |

## Security settings

| Setting | Why |
|---|---|
| `INGEST_API_KEY` | `/ingest` and `/internal/...` check the `x-api-key` header. Only the researcher knows the key, so a random page can't fill the knowledge base with junk |
| `LOCAL_USER_ID` | There is no login (one user on one computer). **Don't put this on the internet as it is** |

## Startup work

When the api starts (FastAPI `lifespan`), it runs `db.migrate()` to add new columns and tables safely. This is why the api must wait for the database to be healthy.
