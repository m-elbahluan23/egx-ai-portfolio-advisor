"""Instrument enums (allowed values) and the tagger's structured output.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

RegionType = Literal[
    "egypt", "north_america", "europe", "asia", "latin_america", "africa",
    "middle_east", "oceania", "global", "international",
]
AssetClassType = Literal["equity", "fixed_income", "real_estate", "commodities", "cash", "alternatives"]
SectorType = Literal[
    "technology", "healthcare", "financials", "consumer_discretionary", "consumer_staples",
    "industrials", "energy", "materials", "utilities", "real_estate", "communication",
    "treasury", "corporate", "mortgage", "government_related", "commodities", "diversified", "other",
]
InstrumentType = Literal["etf", "mutual_fund", "stock", "bond", "bond_fund", "commodity", "reit"]


def check_sum_100(values: dict[str, float], label: str) -> dict[str, float]:
    total = sum(values.values())
    if abs(total - 100) > 3:
        raise ValueError(f"{label} must sum to 100, got {total}")
    return values


# ---------- Tagger structured output ----------
# OpenAI structured outputs need fixed fields (no free dict keys), so each allocation
# is a list of {name, percent} items.

class RegionShare(BaseModel):
    name: RegionType
    percent: float


class SectorShare(BaseModel):
    name: SectorType
    percent: float


class AssetClassShare(BaseModel):
    name: AssetClassType
    percent: float


class InstrumentClassification(BaseModel):
    """What the tagger agent returns for one instrument."""

    rationale: str = Field(description="Short reason for these classifications, written first")
    instrument_type: InstrumentType
    regions: list[RegionShare] = Field(description="Geographic split, percents sum to 100")
    sectors: list[SectorShare] = Field(description="Sector split, percents sum to 100")
    asset_classes: list[AssetClassShare] = Field(description="Asset class split, percents sum to 100")

    @field_validator("regions", "sectors", "asset_classes")
    @classmethod
    def sums_to_100(cls, v, info):
        check_sum_100({s.name: s.percent for s in v}, info.field_name)
        return v

