# `worker` — Celery worker + beat (the agents)

## Why we use it

This is where the AI work happens. It has two jobs:

1. **Worker:** takes analysis jobs from the Valkey queue and runs the **LangGraph analysis graph** and its agents (tagger, reporter, judge, retirement).
2. **Beat (scheduler):** every 2 hours, it starts a research run automatically.

**Celery** is the standard Python tool for background jobs. It reads from the queue, runs the task, retries on failure, and has a built-in scheduler (beat), so we don't need another service for the schedule.

> بالعربي: الـ worker هو اللي بيشتغل في الخلفية. الموقع بيطلب، والـ worker بينفّذ، والنتيجة بتتحفظ في الـ database والموقع بيقراها.

## Configuration in `docker-compose.yml`

```yaml
worker:
  build: ./backend
  env_file: .env
  environment: *backend_env      # same as the api
  command: ["uv", "run", "celery", "-A", "app.worker", "worker", "-B", "--loglevel=info", "--concurrency=2"]
  depends_on:
    db:     { condition: service_healthy }
    valkey: { condition: service_healthy }
```

| Setting | Why |
|---|---|
| `build: ./backend` | Same image as the api, so it shares `repo.py`, `config.py` and the agents. No duplicated code |
| `environment: *backend_env` | A YAML **anchor**: it reuses the api's environment block (`POSTGRES_HOST`, `VALKEY_URL`, `OLLAMA_URL`, `RESEARCHER_URL`) instead of copying it |
| `command:` | Replaces the image's default command (uvicorn) so this container runs Celery instead of the web server |
| `-A app.worker` | Where the Celery app is defined ([backend/app/worker.py](../backend/app/worker.py)). The task names are `advisor.worker.*` |
| `worker` | Run as a job consumer |
| `-B` | Also run **beat** (the scheduler) in the same container. Fine for one worker. With many workers you would run beat once, alone, or jobs would be scheduled twice |
| `--loglevel=info` | Shows each task start and finish in `docker compose logs worker` |
| `--concurrency=2` | Two jobs can run at the same time (for example an analysis and a research run). Higher uses more memory and more OpenAI calls at once |
| No `ports` | Nobody calls the worker. It only pulls from the queue |
| Needs `OPENAI_API_KEY` and `LLM_MODEL` (from `.env`) | The agents call OpenAI |

## Celery settings in code (`worker.py`)

```python
app = Celery("advisor", broker=VALKEY_URL)
app.conf.task_acks_late = True
app.conf.worker_prefetch_multiplier = 1
app.conf.broker_connection_retry_on_startup = True
```

| Setting | Why |
|---|---|
| `broker=VALKEY_URL` | The queue lives in Valkey |
| `task_acks_late = True` | The message is removed from the queue only **after** the job finishes. If the worker crashes in the middle, the job isn't lost |
| `worker_prefetch_multiplier = 1` | Each process takes one job at a time. AI jobs are long, so taking many in advance would make others wait |
| `broker_connection_retry_on_startup` | If Valkey isn't ready yet, keep trying instead of crashing |

> بالعربي: `acks_late` معناها إن الـ worker بيقول "خلصت" في الآخر مش في الأول. لو وقع في النص، الـ job بترجع للـ queue.

### The schedule

```python
if RESEARCH_SCHEDULE_ENABLED:
    app.conf.beat_schedule = {
        "research-every-2-hours": {"task": "advisor.worker.run_research", "schedule": 2 * 60 * 60},
    }
```

- `RESEARCH_SCHEDULE_ENABLED=false` in `.env` turns it off. Every research run uses OpenAI, so turn it off when you aren't using the app to save money.
- Scheduled runs create their own row in `research_runs` (trigger = `schedule`), so they also appear on the Research page.

### One event loop per process

The agents are `async` code, but Celery tasks are normal functions. `_run_async()` keeps **one asyncio event loop open per worker process** and reuses it.
**Why:** `asyncio.run()` makes a new loop for each job and closes it at the end. The OpenAI client keeps its connections tied to the old closed loop, so the **second** job failed with `Event loop is closed`.

## What a job does (the analysis graph)

[backend/app/graph/workflow.py](../backend/app/graph/workflow.py) is a LangGraph `StateGraph`. The graph is fixed by code,
not an LLM choosing tools. This makes it cheaper and more predictable.

1. **start**: marks the job running. **recall**: reads the previous analysis from long-term memory.
2. **tag**: classifies unknown stocks (tagger agent, structured output). **prices**: updates prices (yfinance, `.CA` suffix).
3. Three branches at the same time:
   - **report ⇄ judge**: the reporter writes the report in the user's language and may call its `search_research_notes`
     tool (at most 2 times). The **judge** (structured output) scores it from 0 to 100. Below `JUDGE_RETRY_BELOW` (70) the reporter
     rewrites it with the judge's feedback, up to `JUDGE_MAX_ATTEMPTS` (2) drafts. A final report below `JUDGE_MIN_SCORE` (30)
     is hidden and kept only in `report_payload.blocked_content`. If the judge itself fails, the report is kept without a score.
   - **charts**: plain Python, no LLM.
   - **retirement**: Monte Carlo in Python, then the LLM writes a short explanation.
4. **save**: waits for all three branches, writes the results into the `jobs` row and sets the status
   (`failed` only if all three branches failed). **remember**: saves this analysis's numbers and recommendations to long-term memory.

### Saved after every step (checkpointer) and long-term memory (store)

| What | Where | Why |
|---|---|---|
| `AsyncPostgresSaver` (checkpointer) | `checkpoints*` tables in `db`, `thread_id` = job id | If the worker dies in the middle of a job, Celery delivers it again (`task_acks_late`, after the 15-minute `visibility_timeout`) and the graph continues from its last saved step |
| `AsyncPostgresStore` (store) | `store` table in `db`, namespace `("users", user_id, "analyses")` | Each analysis remembers the previous one: total value, stock weights, recommendations. The reporter gets it through its runtime context and writes "Since Your Last Analysis" |

Both create their tables the first time the worker runs a job (`.setup()`).

### Agents and context

Each agent is a LangChain `create_agent` in [backend/app/agents/](../backend/app/agents/). Its system prompt is built at call time
by a `@dynamic_prompt` middleware from the **runtime context** (`AgentContext`: language, profile, previous analysis), so prompts
stay plain text files (`agents/<name>/prompt.md`). See [agents.md](agents.md) for the full layout.

## Useful commands

| Command | What it does |
|---|---|
| `docker compose logs -f worker` | Follow the worker's log live |
| `docker compose restart worker` | Restart after changing agent code. The code is copied into the image, so after code changes use `docker compose up -d --build worker` |
