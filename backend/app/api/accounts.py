"""Accounts, positions and instruments."""

from fastapi import APIRouter, Depends

from app.api.deps import current_user, own_account, own_position
from app.db import repo
from app.schemas.api import AccountCreate, AccountUpdate, PositionCreate, PositionUpdate

router = APIRouter()


def ensure_instrument(symbol: str) -> None:
    """Unknown symbols get an empty entry; the tagger agent fills it in later."""
    if not repo.get_instrument(symbol):
        repo.upsert_instrument({"symbol": symbol, "name": symbol, "instrument_type": "stock"})


# ---------- accounts ----------

@router.get("/api/accounts")
def get_accounts(user_id: str = Depends(current_user)):
    return repo.list_accounts(user_id)


@router.post("/api/accounts")
def post_account(body: AccountCreate, user_id: str = Depends(current_user)):
    return repo.create_account(user_id, body.model_dump())


@router.put("/api/accounts/{account_id}")
def put_account(account_id: str, body: AccountUpdate, user_id: str = Depends(current_user)):
    own_account(account_id, user_id)
    return repo.update_account(account_id, body.model_dump(exclude_none=True))


@router.delete("/api/accounts/{account_id}")
def delete_account(account_id: str, user_id: str = Depends(current_user)):
    own_account(account_id, user_id)
    repo.delete_account(account_id)
    return {"message": "Account deleted"}


@router.get("/api/accounts/{account_id}/positions")
def get_positions(account_id: str, user_id: str = Depends(current_user)):
    own_account(account_id, user_id)
    positions = [
        {**p, "instrument": repo.get_instrument(p["symbol"])}
        for p in repo.list_positions(account_id)
    ]
    return {"positions": positions}


# ---------- positions ----------

@router.post("/api/positions")
def post_position(body: PositionCreate, user_id: str = Depends(current_user)):
    own_account(body.account_id, user_id)
    symbol = body.symbol.strip().upper()
    ensure_instrument(symbol)
    return repo.add_position(body.account_id, symbol, body.quantity)


@router.put("/api/positions/{position_id}")
def put_position(position_id: str, body: PositionUpdate, user_id: str = Depends(current_user)):
    own_position(position_id, user_id)
    return repo.update_position(position_id, body.quantity)


@router.delete("/api/positions/{position_id}")
def delete_position(position_id: str, user_id: str = Depends(current_user)):
    own_position(position_id, user_id)
    repo.delete_position(position_id)
    return {"message": "Position deleted"}


@router.get("/api/instruments")
def get_instruments():
    return repo.list_instruments()
