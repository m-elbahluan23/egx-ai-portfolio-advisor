# `db` — PostgreSQL + pgvector

## Why we use it

The app needs to store two kinds of data:

1. **Normal data:** users, accounts, positions, instruments (stocks), analysis jobs, research runs.
2. **Vectors:** research notes turned into lists of 384 numbers, so we can search them by meaning.

**One PostgreSQL database** does both, because the **pgvector** extension adds a `vector` column type to PostgreSQL.

- One service instead of two, so it's simpler to run and back up.
- Plain SQL for everything, including vector search.
- Free and open source.

> بالعربي: الـ vector هو تمثيل للنص كأرقام. نصّين معناهم قريب هيبقى عندهم vectors قريبة من بعض، وده اللي بيخلّينا ندوّر بالمعنى مش بالكلمة بالظبط.

## Configuration in `docker-compose.yml`

```yaml
db:
  image: pgvector/pgvector:pg16
  environment:
    POSTGRES_USER: ${POSTGRES_USER}
    POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    POSTGRES_DB: ${POSTGRES_DB}
  volumes:
    - db_data:/var/lib/postgresql/data
    - ./backend/migrations:/docker-entrypoint-initdb.d:ro
  ports:
    - "127.0.0.1:5433:5432"
  healthcheck:
    test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
```

| Setting | Why |
|---|---|
| `image: pgvector/pgvector:pg16` | Official PostgreSQL 16 with pgvector already installed. With the plain `postgres` image you would have to install pgvector yourself |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Creates the user and the database on first start. Values come from `.env`, so the api and worker use the same ones |
| `db_data:/var/lib/postgresql/data` | Named volume, so your data survives `docker compose down` and restarts |
| `./backend/migrations:/docker-entrypoint-initdb.d:ro` | Any `.sql` file in this folder runs automatically **only the first time** the database is created. That's how `001_schema.sql` builds the tables. `:ro` = read-only |
| `ports: 5433:5432` | Lets you connect from Windows with a DB tool (DBeaver, pgAdmin, `psql`) on **localhost:5433**. Not needed by the other containers. 5433, not 5432, because a PostgreSQL installed on Windows often already uses 5432 |
| `healthcheck: pg_isready` | The api and worker wait until PostgreSQL really accepts connections, not just until the container starts |

## The schema (`backend/migrations/001_schema.sql`)

| Part | Why |
|---|---|
| `CREATE EXTENSION "uuid-ossp"` | Makes random UUID ids for accounts, positions and jobs |
| `CREATE EXTENSION vector` | Turns on pgvector |
| Tables `users`, `instruments`, `accounts`, `positions`, `jobs` | The portfolio data |
| `research_docs.embedding vector(384)` | 384 because the embedding model `all-minilm` gives exactly 384 numbers. The two must match, or inserts fail |
| `USING hnsw (embedding vector_cosine_ops)` | An index for fast vector search. **Cosine** compares the direction of vectors, which is the normal way to compare text meaning |
| `CREATE OR REPLACE TRIGGER` for `updated_at` | Updates the `updated_at` time automatically on every change |

> بالعربي: الـ HNSW index بيخلّي البحث في الـ vectors سريع من غير ما نقارن السؤال بكل صف في الجدول.

## Later changes: migrations in code

`001_schema.sql` runs only once, on an empty database. Newer columns (age, retirement age, risk level, language, onboarded) and the `research_runs` table are added by `migrate()` in [backend/app/db/migrate.py](../backend/app/db/migrate.py), which runs every time the api starts. Each step uses `IF NOT EXISTS`, so running it again is safe.

## How the code connects

[backend/app/core/config.py](../backend/app/core/config.py) builds the address:

```
postgresql://POSTGRES_USER:POSTGRES_PASSWORD@POSTGRES_HOST:5432/POSTGRES_DB
```

- Inside Docker, `POSTGRES_HOST=db` (set in compose).
- On Windows (running scripts outside Docker), it falls back to `localhost`.

The code uses **psycopg with a connection pool**, so each request doesn't open a new connection.

## Useful commands

| Command | What it does |
|---|---|
| `docker compose exec db psql -U advisor -d advisor` | Opens a SQL prompt inside the database |
| `docker compose down -v` | Deletes **all** data (the volume). Next start runs `001_schema.sql` again |
