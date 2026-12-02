"""Pydantic models for the API request bodies."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    language: Optional[Literal["en", "ar"]] = None


class OnboardingRequest(BaseModel):
    """The start-up questions."""

    language: Literal["en", "ar"]
    age: int = Field(ge=18, le=80)
    retirement_age: int = Field(ge=30, le=85)
    monthly_income_goal: float = Field(gt=0, description="EGP per month wanted in retirement, in today's money")
    monthly_savings: float = Field(ge=0, description="EGP the user can invest each month")
    risk_level: Literal["low", "medium", "high"]

    @field_validator("retirement_age")
    @classmethod
    def after_current_age(cls, v, info):
        age = info.data.get("age")
        if age is not None and v <= age:
            raise ValueError("Retirement age must be higher than current age")
        return v


class AccountCreate(BaseModel):
    account_name: str
    account_purpose: Optional[str] = None
    cash_balance: float = 0
    cash_interest: float = 0


class AccountUpdate(BaseModel):
    account_name: Optional[str] = None
    account_purpose: Optional[str] = None
    cash_balance: Optional[float] = None
    cash_interest: Optional[float] = None


class PositionCreate(BaseModel):
    account_id: str
    symbol: str
    quantity: float


class PositionUpdate(BaseModel):
    quantity: float


class AnalyzeRequest(BaseModel):
    analysis_type: str = "portfolio"
    options: dict = {}


class IngestRequest(BaseModel):
    text: str
    metadata: dict = {}


class SearchRequest(BaseModel):
    query: str
    k: int = 5


class ResearchStartRequest(BaseModel):
    topic: Optional[str] = None
    mode: Optional[Literal["mcp", "simple"]] = None


class ResearchFinish(BaseModel):
    status: Literal["completed", "failed"]
    result: Optional[dict] = None
    error: Optional[str] = None
