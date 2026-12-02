"""Shared route dependencies and checks.

No login: every request belongs to LOCAL_USER_ID. Internal routes (researcher -> API) need x-api-key.
"""

from fastapi import HTTPException

from app.core.config import INGEST_API_KEY, LOCAL_USER_ID
from app.db import repo


def current_user() -> str:
    """No login: always the single local user."""
    repo.get_or_create_user(LOCAL_USER_ID)
    return LOCAL_USER_ID


def own_account(account_id: str, user_id: str) -> dict:
    account = repo.get_account(account_id)
    if not account or account["user_id"] != user_id:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


def own_position(position_id: str, user_id: str) -> dict:
    position = repo.get_position(position_id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    own_account(position["account_id"], user_id)
    return position


def require_key(x_api_key: str) -> None:
    if x_api_key != INGEST_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
