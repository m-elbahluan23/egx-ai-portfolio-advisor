"""The local user and the start-up questions."""

from fastapi import APIRouter, Depends

from app.api.deps import current_user
from app.db import repo
from app.schemas.api import OnboardingRequest, UserUpdate

router = APIRouter()

@router.get("/api/user")
def get_user(user_id: str = Depends(current_user)):
    return {"user": repo.get_or_create_user(user_id), "created": False}


@router.put("/api/user")
def put_user(body: UserUpdate, user_id: str = Depends(current_user)):
    return repo.update_user(user_id, body.model_dump(exclude_none=True))


@router.post("/api/onboarding")
def onboarding(body: OnboardingRequest, user_id: str = Depends(current_user)):
    """Save the start-up answers. Can be sent again to change them."""
    return {"user": repo.save_profile(user_id, body.model_dump())}
