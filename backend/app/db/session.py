"""PostgreSQL access with psycopg.

SQL uses psycopg named parameters: %(name)s
Rows come back as dicts with JSON-safe values (UUID/date -> str, Decimal -> float),
so they can go straight into FastAPI responses and agent prompts.
"""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.core.config import DATABASE_URL

_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=5, kwargs={"row_factory": dict_row})
    return _pool


def _clean(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _clean_row(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {k: _clean(v) for k, v in row.items()}


def _params(params: dict | None) -> dict | None:
    """Wrap dicts/lists as JSONB so they can be stored in JSONB columns."""
    if params is None:
        return None
    return {k: Jsonb(v) if isinstance(v, (dict, list)) else v for k, v in params.items()}


def query(sql: str, params: dict | None = None) -> list[dict]:
    with pool().connection() as conn:
        rows = conn.execute(sql, _params(params)).fetchall()
    return [_clean_row(r) for r in rows]


def query_one(sql: str, params: dict | None = None) -> dict | None:
    with pool().connection() as conn:
        row = conn.execute(sql, _params(params)).fetchone()
    return _clean_row(row)


def execute(sql: str, params: dict | None = None) -> int:
    """Run an INSERT/UPDATE/DELETE. Returns the number of rows changed."""
    with pool().connection() as conn:
        cur = conn.execute(sql, _params(params))
        return cur.rowcount
