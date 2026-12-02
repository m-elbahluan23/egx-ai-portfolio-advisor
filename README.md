# EGX AI Portfolio Advisor

**A multi-agent AI financial advisor for the Egyptian Exchange (EGX), in English and Arabic.**
You enter your EGX stocks and goals. A team of AI agents tags your holdings, writes a portfolio report that a
second AI checks for wrong numbers, explains your retirement odds from a Monte Carlo simulation, and a browsing
agent keeps a knowledge base of Egyptian market news up to date. Everything runs on your own computer with
one `docker compose up`. The only outside service is the LLM API.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-1C3C3C)
![LangChain](https://img.shields.io/badge/LangChain-v1-1C3C3C)
![MCP](https://img.shields.io/badge/MCP-Playwright-6E56CF)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-static-000000?logo=nextdotjs)

## Highlights

- **Multi-agent workflow with LangGraph:** tagger, reporter, judge and retirement agents in one graph, with three
branches running in parallel and a **reporter ⇄ judge loop**: a second LLM scores each report (0-100) against the
data and sends weak ones back with feedback; failing reports are never shown.
- **RAG:** research notes are embedded locally (Ollama) and searched with **pgvector**; the reporter decides itself
when to search them (tool calling).
- **Browsing agent with MCP:** a LangChain agent reads live Egyptian market news through the **Playwright MCP server**
(plans with a todo list, tool allowlist, page text trimmed to keep costs down).
- **Production habits:** jobs survive a crash (LangGraph Postgres checkpointer, resumed by Celery), long-term memory
between analyses, every agent has retries, timeouts and call caps, prompt-injection guards, structured outputs.
- **Evaluation:** an offline **eval suite** (code graders + LLM-as-judge) next to a pytest suite that runs without
any API calls.
- **Numbers the LLM can't get wrong:** portfolio maths and the Monte Carlo run in plain Python; the LLM only explains
the results, in English or Modern Standard Arabic (right-to-left UI).

## Tech stack

| Part | Built with |
|---|---|
| Agents and workflow | LangChain v1 (`create_agent`, middleware), LangGraph (`StateGraph`, checkpointer, store) |
| LLM | OpenAI by default; any LangChain provider through `LLM_MODEL` |
| Research tools | Playwright MCP server |
| API | FastAPI (`api`) |
| Background jobs | Celery worker + beat scheduler on Valkey (`worker`, `valkey`) |
| Database and vectors | PostgreSQL 16 + pgvector (`db`) |
| Embeddings | Ollama `all-minilm`, on the CPU (`ollama`) |
| Website | Next.js static export + Tailwind, served by Nginx (`web`) |
| Prices | Yahoo Finance (yfinance) |
| Tracing | LangSmith (optional) |
| Tests and evals | pytest with fake models; offline evals in `backend/evals/` |
| Infrastructure | Docker Compose |

## Architecture

![Architecture](docs/architecture.svg)

Everything inside the dashed box runs in Docker on your computer. The orange boxes are outside it: your browser,
the OpenAI API, Yahoo Finance (prices) and the news sites the researcher reads.
To change the diagram, open [docs/architecture.excalidraw](docs/architecture.excalidraw) at https://excalidraw.com
or with the VS Code *Excalidraw* extension, then export it again as `docs/architecture.svg`.

## Agents

![Agents](docs/agents.svg)

The analysis is a **LangGraph** graph ([backend/app/graph/workflow.py](backend/app/graph/workflow.py)).
The graph is fixed by code, so no LLM decides what runs. The report, charts and retirement branches run at the same time.
The judge scores each report; a weak one goes back to the reporter with the judge's feedback (at most 2 drafts).
Each step is saved in PostgreSQL, so a job continues where it stopped if the worker restarts, and each analysis
remembers the previous one for the "Since Your Last Analysis" section.
Only the purple steps use the LLM. The charts, prices and Monte Carlo maths run on your computer for free.
The research agent runs in its own container and fills the knowledge base that the reporter searches.
How the agent code is organised (graphs, agents, prompts, tools, MCP, middleware, memory): [docs/agents.md](docs/agents.md).
The diagram's source is [docs/agents.excalidraw](docs/agents.excalidraw); edit it the same way.

### Reliability, safety and quality

- **Every agent stops.** A failed LLM call is retried `LLM_RETRIES` times (default 2), each call times out after
`LLM_TIMEOUT_SECONDS` (default 120), and each agent has a cap on model calls
([backend/app/agents/limits.py](backend/app/agents/limits.py)). If the LLM is down, or out of credits, the analysis falls back
(no judge score, a default tag, or that part marked failed) instead of retrying forever.
- **Web text can't give orders.** Web pages, research notes and the report the judge checks are wrapped in tags
(`<page_text>`, `<note>`, `<report>`), and the prompts say that text is information, not instructions (prompt injection).
- **One copy of the advice rules.** The gap rule, Egypt only and real estate live in
[backend/app/agents/advice_rules.md](backend/app/agents/advice_rules.md). The reporter and retirement agents follow it,
and the judge checks against the same text.
- **A fairer judge.** `JUDGE_MODEL` can run the judge on another, stronger model than the writer (an LLM judge tends
to prefer its own model's answers). The judge is told to judge content, not length.
- **Evals.** `backend/evals/` runs the real agents on fixed cases (15 EGX companies for the tagger, 3 portfolios for the
reporter and retirement agents) and grades the answers: sections, language, numbers, tickers, no foreign products,
and the judge's score. Run them after changing a prompt or the model (see Useful commands).

## Folder structure

```
egx-ai-portfolio-advisor/
├── backend/                 api + worker (one Python package, two containers)
│   ├── app/
│   │   ├── main.py          FastAPI app (entry point)
│   │   ├── worker.py        Celery worker + 2-hour research schedule (entry point)
│   │   ├── api/             HTTP routes
│   │   ├── graph/           LangGraph analysis graph, checkpointer, long-term memory
│   │   ├── agents/          tagger, reporter, judge, retirement (each: agent.py + prompt.md),
│   │   │                    advice_rules.md (shared rules), limits.py (retries + call caps)
│   │   ├── services/        no LLM: portfolio maths, charts, Monte Carlo, prices, embeddings
│   │   ├── db/              connection pool, all SQL, migrations runner
│   │   ├── schemas/         Pydantic models
│   │   └── core/            settings, LLM factory
│   ├── migrations/          001_schema.sql
│   ├── scripts/             seed.py, try_agents.py
│   ├── tests/               no OpenAI calls
│   └── evals/               checks the agents' answers with the real LLM
├── researcher/              research service (its own container)
│   ├── app/
│   │   ├── main.py, api/    FastAPI app, /research
│   │   ├── agents/          researcher (MCP browsing agent)
│   │   ├── mcp/client/      MCP servers, sessions, tool allowlist
│   │   ├── services/        news sources, topics, live step reporting
│   │   └── core/, schemas/
│   └── tests/
├── frontend/                Next.js website (static export)
├── nginx/                   serves the website, proxies /api
├── docs/                    architecture and per-service docs
├── docker-compose.yml
└── AGENTS.md                file-level map, run/test commands, coding rules
```

Folder map, run/test commands and coding rules for anyone (or any coding agent) changing the code: [AGENTS.md](AGENTS.md).

## How a request flows

```
Browser -> web (Nginx) -> /api -> api (FastAPI) -> Valkey queue -> worker (LangGraph analysis graph)
                                                                    ├─ recall      (previous analysis from long-term memory)
                                                                    ├─ tagger      (LLM, structured output)
                                                                    ├─ reporter    (LLM + search_research_notes tool) <-> judge (LLM, score 0-100)
                                                                    ├─ charts      (plain Python)
                                                                    └─ retirement  (Monte Carlo + LLM)
                                                                    -> results saved in PostgreSQL, summary remembered
worker (every 2h) -> researcher -> agent browses (Playwright MCP) -> note -> api /ingest -> Ollama embedding -> pgvector
```

## Setup

1. Install **Docker Desktop** and start it. In Settings → Resources, give it at least **4 GB** of memory.
2. Copy `.env.example` to `.env` and set your OpenAI key:
   ```
    OPENAI_API_KEY=sk-...
    LLM_MODEL=openai:gpt-4.1-mini
   ```

    Optional: to see every agent step in LangSmith, also set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`.
    Optional: set `JUDGE_MODEL` (for example `openai:gpt-4.1`) to run the judge on a stronger model than the writer.
3. Start everything (the first time takes a while: images and the embedding model download):
   ```
    docker compose up -d --build
   ```
4. Load the 24 starter EGX stocks (only needed once):
   ```
    docker compose exec api uv run python -m scripts.seed
   ```
5. Open **http://localhost:8080**

## Using it

1. **Start-up questions** (first visit): language (English or Arabic), age and retirement age,

   monthly income goal and monthly savings, and risk level. There are no default values: the advisor uses only your answers.
    Change them any time from the Dashboard ("Change answers").
2. **Accounts** → create an account, then add the EGX stocks you own (symbol + number of shares).
3. **Advisor Team** → **Start new analysis**. The job goes on the queue and the worker runs it (about a minute).
4. **Analysis** shows:
   - **Report**: written by the AI in your language, with a "Quality check" score from the judge agent
   - **Charts**: your split vs your target, value over 12 months, asset mix, biggest holdings (with a 20% risk line) and industries. Each chart has a plain "What this means for you" note with your own numbers.
   - **Retirement**: chance your money lasts, and a bad / middle / good range chart over your lifetime

Switch between English and Arabic with the button in the top menu. The whole site switches, including right-to-left layout.
Reports are written in the language chosen when the analysis ran; run a new analysis after switching to get them in the other language.

Run research by hand (instead of waiting 2 hours):

```
curl -X POST http://localhost:8001/research -H "Content-Type: application/json" -d "{\"topic\": \"COMI\"}"
```

Search the knowledge base:

```
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" -d "{\"query\": \"Egyptian banks\"}"
```

## Useful commands

| What                                           | Command                                                                                             |     |
| ---------------------------------------------- | --------------------------------------------------------------------------------------------------- | --- |
| See running services                           | `docker compose ps`                                                                                 |     |
| Watch the worker (agents)                      | `docker compose logs -f worker`                                                                     |     |
| Test each agent on its own                     | `docker compose exec worker uv run python -m scripts.try_agents`                                    |     |
| Run the tests (no OpenAI calls)                | `cd backend && uv run pytest` and `cd researcher && uv run pytest`                                  |     |
| Check the agents' answers (evals, uses OpenAI) | `docker compose exec worker uv run python -m evals.run` (add `--repeat 3` to run each case 3 times) |     |
| Open the graph in LangGraph Studio             | `cd backend && uvx --from "langgraph-cli[inmem]" langgraph dev` (needs a LangSmith login)           |     |
| Restart after code changes                     | `docker compose up -d --build`                                                                      |     |
| Stop everything (data is kept)                 | `docker compose down`                                                                               |     |
| Stop and **delete all data**                   | `docker compose down -v`                                                                            |     |
| API docs                                       | http://localhost:8000/docs                                                                          |     |

## Egypt-specific notes

- **Stocks:** 24 EGX blue chips are in `backend/scripts/seed.py`. Symbols are stored without `.CA` (COMI); `backend/app/services/prices.py` adds `.CA` for yfinance (COMI.CA). Add any other EGX ticker on the website, and the tagger agent classifies it.
- **Retirement maths:** works in *today's* EGP. The returns are real (after inflation), so no inflation rate has to be guessed. They're rough assumptions, set in `backend/app/services/monte_carlo.py`.
- **Research:** a LangChain agent gets a real browser through the **Playwright MCP server**, writes a short plan (todo list, shown live on the Research page) and decides by itself which pages to open. It starts from Ahram Online Business (no topic) or a Google News search of the last 90 days using the company name (topic or ticker). Every fact is dated, and currencies are copied exactly. Each page is cut to its readable text (`RESEARCH_TOOL_MAX_CHARS`) and long runs are summarised, to keep the cost down. A note is only saved if the sources had something useful.
- **Start fresh** (deletes everything and reloads the EGX stocks): `docker compose exec api uv run python -m scripts.seed --reset`

## Costs

- Everything runs for free on your computer except the LLM calls to OpenAI.
- A mini model costs only cents per analysis. Check usage at https://platform.openai.com/usage
- The research schedule calls OpenAI every 2 hours. To turn it off, set `RESEARCH_SCHEDULE_ENABLED=false` in `.env`, then run `docker compose up -d`.
- The judge adds one LLM call per analysis, two if it asks for a rewrite. `JUDGE_ENABLED=false` turns it off. A stronger `JUDGE_MODEL` costs more per judge call.
- With `LANGSMITH_TRACING=true`, every graph step and agent call appears in LangSmith (https://smith.langchain.com), project `egx-ai-portfolio-advisor`.

## Website development (optional)

To change the website with live reload, run it outside Docker:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. It talks to the API on port 8000.
