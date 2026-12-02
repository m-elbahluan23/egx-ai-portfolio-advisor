"""Tagger agent: classifies instruments that have no allocation data (structured output)."""

import asyncio
import logging
from functools import lru_cache

from langchain.agents import create_agent

from app.services import prices
from app.db import repo
from app.core.llm import get_model
from app.agents.limits import limits
from app.agents.prompts import load_prompt
from app.schemas.instruments import InstrumentClassification

log = logging.getLogger(__name__)

SAFE_DEFAULT = {  # used if the model's answer is invalid; every instrument here is an EGX listing
    "allocation_regions": {"egypt": 100},
    "allocation_sectors": {"other": 100},
    "allocation_asset_class": {"equity": 100},
}


@lru_cache
def agent():
    # The answer is not read by the investor, so no language rule and no runtime context
    return create_agent(
        get_model(),
        system_prompt=load_prompt("tagger"),
        response_format=InstrumentClassification,
        middleware=limits(model_calls=3),
        name="tagger",
    )


def needs_tagging(instrument: dict) -> bool:
    return not (
        instrument.get("allocation_regions")
        and instrument.get("allocation_sectors")
        and instrument.get("allocation_asset_class")
    )


async def classify(symbol: str, name: str) -> dict:
    try:
        out = await agent().ainvoke({"messages": [{"role": "user", "content": f"Classify: {symbol} ({name})"}]})
        c: InstrumentClassification = out["structured_response"]
        log.info("Tagged %s: %s", symbol, c.rationale)
        return {
            "instrument_type": c.instrument_type,
            "allocation_regions": {r.name: r.percent for r in c.regions},
            "allocation_sectors": {s.name: s.percent for s in c.sectors},
            "allocation_asset_class": {a.name: a.percent for a in c.asset_classes},
        }
    except Exception as exc:
        log.warning("Tagger failed for %s, using safe default: %s", symbol, exc)
        return {"instrument_type": "stock", **SAFE_DEFAULT}


async def tag_missing(symbols: list[str]) -> list[str]:
    """Classify every instrument in `symbols` that lacks allocations. Returns the tagged symbols."""
    tagged = []
    for symbol in symbols:
        inst = repo.get_instrument(symbol)
        if inst and needs_tagging(inst):
            name = inst["name"]
            if not name or name.upper() == symbol.upper():
                # A symbol typed on the website is saved with no name, and three letters are not enough
                # to classify a company ("HELI" was guessed as energy; it is Heliopolis Housing).
                name = await asyncio.to_thread(prices.company_name, symbol) or symbol
            data = await classify(symbol, name)
            repo.upsert_instrument({"symbol": symbol, "name": name, **data})
            tagged.append(symbol)
    return tagged
