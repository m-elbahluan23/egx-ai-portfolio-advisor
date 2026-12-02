"""Database functions for each table. All SQL lives here."""

from app.db.session import execute, query, query_one

# ---------- users ----------

def get_or_create_user(user_id: str) -> dict:
    user = query_one("SELECT * FROM users WHERE user_id = %(id)s", {"id": user_id})
    if user:
        return user
    # No default goals: the user fills them in through the start-up questions (onboarded = false)
    execute(
        "INSERT INTO users (user_id, display_name, onboarded) VALUES (%(id)s, 'Local User', FALSE) "
        "ON CONFLICT DO NOTHING",
        {"id": user_id},
    )
    return query_one("SELECT * FROM users WHERE user_id = %(id)s", {"id": user_id})


# Target split between stocks and safer assets (cash, bonds, gold) for each risk level
RISK_TARGETS = {
    "low": {"equity": 40, "safe": 60},
    "medium": {"equity": 60, "safe": 40},
    "high": {"equity": 80, "safe": 20},
}


def save_profile(user_id: str, answers: dict) -> dict:
    """Store the start-up answers and the goals worked out from them."""
    get_or_create_user(user_id)
    targets = RISK_TARGETS[answers["risk_level"]]
    data = {
        **answers,
        "years_until_retirement": answers["retirement_age"] - answers["age"],
        "target_retirement_income": answers["monthly_income_goal"] * 12,
        "asset_class_targets": targets,
        "region_targets": {"egypt": 100},
        "onboarded": True,
    }
    return update_user(user_id, data)


def update_user(user_id: str, data: dict) -> dict:
    if data:
        sets = ", ".join(f"{k} = %({k})s" for k in data)
        execute(f"UPDATE users SET {sets} WHERE user_id = %(user_id)s", {**data, "user_id": user_id})
    return query_one("SELECT * FROM users WHERE user_id = %(id)s", {"id": user_id})


# ---------- instruments ----------

def list_instruments() -> list[dict]:
    return query("SELECT * FROM instruments ORDER BY symbol")


def get_instrument(symbol: str) -> dict | None:
    return query_one("SELECT * FROM instruments WHERE symbol = %(s)s", {"s": symbol})


def upsert_instrument(data: dict) -> None:
    execute(
        """INSERT INTO instruments (symbol, name, instrument_type, current_price,
                                    allocation_regions, allocation_sectors, allocation_asset_class)
           VALUES (%(symbol)s, %(name)s, %(instrument_type)s, %(current_price)s,
                   %(allocation_regions)s, %(allocation_sectors)s, %(allocation_asset_class)s)
           ON CONFLICT (symbol) DO UPDATE SET
               name = EXCLUDED.name,
               instrument_type = EXCLUDED.instrument_type,
               current_price = COALESCE(EXCLUDED.current_price, instruments.current_price),
               allocation_regions = EXCLUDED.allocation_regions,
               allocation_sectors = EXCLUDED.allocation_sectors,
               allocation_asset_class = EXCLUDED.allocation_asset_class""",
        {
            "current_price": None,
            "allocation_regions": {},
            "allocation_sectors": {},
            "allocation_asset_class": {},
            "instrument_type": "stock",
            **data,
        },
    )


def set_price(symbol: str, price: float) -> None:
    execute("UPDATE instruments SET current_price = %(p)s WHERE symbol = %(s)s", {"p": price, "s": symbol})


# ---------- accounts ----------

def list_accounts(user_id: str) -> list[dict]:
    return query("SELECT * FROM accounts WHERE user_id = %(u)s ORDER BY created_at", {"u": user_id})


def get_account(account_id: str) -> dict | None:
    return query_one("SELECT * FROM accounts WHERE id = %(id)s", {"id": account_id})


def create_account(user_id: str, data: dict) -> dict:
    return query_one(
        """INSERT INTO accounts (user_id, account_name, account_purpose, cash_balance, cash_interest)
           VALUES (%(u)s, %(account_name)s, %(account_purpose)s, %(cash_balance)s, %(cash_interest)s)
           RETURNING *""",
        {"u": user_id, **data},
    )


def update_account(account_id: str, data: dict) -> dict | None:
    if data:
        sets = ", ".join(f"{k} = %({k})s" for k in data)
        execute(f"UPDATE accounts SET {sets} WHERE id = %(id)s", {**data, "id": account_id})
    return get_account(account_id)


def delete_account(account_id: str) -> None:
    execute("DELETE FROM accounts WHERE id = %(id)s", {"id": account_id})


def delete_all_accounts(user_id: str) -> int:
    return execute("DELETE FROM accounts WHERE user_id = %(u)s", {"u": user_id})


# ---------- positions ----------

def list_positions(account_id: str) -> list[dict]:
    """Positions with their instrument name, type and current price (the website shows these)."""
    return query(
        """SELECT p.*, i.name AS instrument_name, i.instrument_type, i.current_price
           FROM positions p JOIN instruments i ON i.symbol = p.symbol
           WHERE p.account_id = %(a)s ORDER BY p.symbol""",
        {"a": account_id},
    )


def get_position(position_id: str) -> dict | None:
    return query_one("SELECT * FROM positions WHERE id = %(id)s", {"id": position_id})


def add_position(account_id: str, symbol: str, quantity: float) -> dict:
    return query_one(
        """INSERT INTO positions (account_id, symbol, quantity)
           VALUES (%(a)s, %(s)s, %(q)s)
           ON CONFLICT (account_id, symbol) DO UPDATE SET quantity = EXCLUDED.quantity
           RETURNING *""",
        {"a": account_id, "s": symbol, "q": quantity},
    )


def update_position(position_id: str, quantity: float) -> dict | None:
    execute("UPDATE positions SET quantity = %(q)s WHERE id = %(id)s", {"q": quantity, "id": position_id})
    return get_position(position_id)


def delete_position(position_id: str) -> None:
    execute("DELETE FROM positions WHERE id = %(id)s", {"id": position_id})


# ---------- reset ----------

# Order matters: children before parents (foreign keys). LangGraph's *_migrations tables are kept.
DATA_TABLES = [
    "jobs", "positions", "accounts", "instruments", "users",
    "research_docs", "research_runs",
    "checkpoint_writes", "checkpoint_blobs", "checkpoints",  # LangGraph checkpoints
    "store",                                                   # LangGraph long-term memory
]


def reset_all_data() -> None:
    """Delete every row of app data. Tables that don't exist yet are skipped."""
    existing = {r["tablename"] for r in query("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
    for table in DATA_TABLES:
        if table in existing:
            execute(f"DELETE FROM {table}")


def user_symbols(user_id: str) -> list[str]:
    rows = query(
        """SELECT DISTINCT p.symbol FROM positions p
           JOIN accounts a ON a.id = p.account_id WHERE a.user_id = %(u)s""",
        {"u": user_id},
    )
    return [r["symbol"] for r in rows]


# ---------- jobs ----------

def create_job(user_id: str, job_type: str, request_payload: dict) -> dict:
    return query_one(
        """INSERT INTO jobs (user_id, job_type, status, request_payload)
           VALUES (%(u)s, %(t)s, 'pending', %(p)s) RETURNING *""",
        {"u": user_id, "t": job_type, "p": request_payload},
    )


def get_job(job_id: str) -> dict | None:
    return query_one("SELECT * FROM jobs WHERE id = %(id)s", {"id": job_id})


def list_jobs(user_id: str, limit: int = 20) -> list[dict]:
    return query(
        "SELECT * FROM jobs WHERE user_id = %(u)s ORDER BY created_at DESC LIMIT %(l)s",
        {"u": user_id, "l": limit},
    )


def set_job_status(job_id: str, status: str, error: str | None = None) -> None:
    extra = ""
    if status == "running":
        extra = ", started_at = NOW()"
    elif status in ("completed", "failed"):
        extra = ", completed_at = NOW()"
    execute(
        f"UPDATE jobs SET status = %(s)s, error_message = %(e)s{extra} WHERE id = %(id)s",
        {"s": status, "e": error, "id": job_id},
    )


_PAYLOAD_FIELDS = {"report_payload", "charts_payload", "retirement_payload", "summary_payload"}


def set_job_payload(job_id: str, field: str, payload: dict) -> None:
    if field not in _PAYLOAD_FIELDS:
        raise ValueError(f"Unknown payload field: {field}")
    execute(f"UPDATE jobs SET {field} = %(p)s WHERE id = %(id)s", {"p": payload, "id": job_id})


# ---------- portfolio (used by the agents) ----------

def load_portfolio(user_id: str) -> dict:
    """User + accounts + positions with their instrument data, in one dict."""
    user = get_or_create_user(user_id)
    accounts = []
    for acc in list_accounts(user_id):
        positions = query(
            """SELECT p.symbol, p.quantity, i.name, i.instrument_type, i.current_price,
                      i.allocation_regions, i.allocation_sectors, i.allocation_asset_class
               FROM positions p JOIN instruments i ON i.symbol = p.symbol
               WHERE p.account_id = %(a)s ORDER BY p.symbol""",
            {"a": acc["id"]},
        )
        accounts.append({**acc, "positions": positions})
    return {"user": user, "accounts": accounts}


# ---------- research runs (shown live on the Research page) ----------

def create_research_run(topic: str | None, trigger: str = "manual") -> dict:
    # mode is always 'mcp' now; the column stays so older runs (some 'simple') still show
    return query_one(
        """INSERT INTO research_runs (topic, mode, trigger, status)
           VALUES (%(t)s, 'mcp', %(g)s, 'pending') RETURNING *""",
        {"t": topic, "g": trigger},
    )


def get_research_run(run_id: str) -> dict | None:
    return query_one("SELECT * FROM research_runs WHERE id = %(id)s", {"id": run_id})


def list_research_runs(limit: int = 20) -> list[dict]:
    return query(
        """SELECT id, topic, mode, trigger, status, result, error, created_at, finished_at,
                  jsonb_array_length(steps) AS step_count
           FROM research_runs ORDER BY created_at DESC LIMIT %(l)s""",
        {"l": limit},
    )


def add_research_step(run_id: str, step: dict) -> None:
    execute(
        """UPDATE research_runs SET status = 'running', steps = steps || %(s)s
           WHERE id = %(id)s""",
        {"s": [step], "id": run_id},
    )


def finish_research_run(run_id: str, status: str, result: dict | None = None, error: str | None = None) -> None:
    execute(
        """UPDATE research_runs SET status = %(st)s, result = %(r)s, error = %(e)s, finished_at = NOW()
           WHERE id = %(id)s""",
        {"st": status, "r": result, "e": error, "id": run_id},
    )


def list_research_docs(limit: int = 30) -> list[dict]:
    return query(
        "SELECT id, text, metadata, created_at FROM research_docs ORDER BY created_at DESC LIMIT %(l)s",
        {"l": limit},
    )
