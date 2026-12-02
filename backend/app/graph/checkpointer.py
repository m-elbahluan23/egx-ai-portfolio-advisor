"""Persistence for the analysis graph, both in the existing PostgreSQL database:

  checkpointer  the graph's state after every step, so a job continues where it stopped
  store         long-term memory between analyses (graph/memory.py)

Used by the worker:  async with postgres_persistence() as (checkpointer, store): ...
"""

from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore

from app.core.config import DATABASE_URL

# Per worker process (not per job): the tables only need creating once
_persistence_ready = False


@asynccontextmanager
async def postgres_persistence():
    global _persistence_ready
    async with (AsyncPostgresSaver.from_conn_string(DATABASE_URL) as checkpointer,
                AsyncPostgresStore.from_conn_string(DATABASE_URL) as store):
        if not _persistence_ready:  # creates the checkpoint and memory tables the first time
            await checkpointer.setup()
            await store.setup()
            _persistence_ready = True
        yield checkpointer, store
