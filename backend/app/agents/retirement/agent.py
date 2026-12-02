"""Retirement agent: the Monte Carlo runs in plain Python (app/services/monte_carlo.py),
then the LLM explains the result in the investor's language."""

import json
from datetime import datetime, timezone
from functools import lru_cache

from langchain.agents import create_agent

from app.services.monte_carlo import PLAN_TO_AGE, RUNS, allocation_weights, explain, monte_carlo, seed_for
from app.services.portfolio import summary_text, total_value
from app.agents.context import AgentContext
from app.agents.limits import limits
from app.core.llm import get_model
from app.agents.prompts import system_prompt


@lru_cache
def agent():
    return create_agent(
        get_model(),
        context_schema=AgentContext,
        middleware=[system_prompt("retirement"), *limits(model_calls=3)],
        name="retirement",
    )


async def run(portfolio: dict, ctx: AgentContext) -> dict:
    user = portfolio["user"]
    age = int(user["age"])
    retire_age = int(user["retirement_age"])
    monthly_income = float(user["monthly_income_goal"])
    monthly_saving = float(user["monthly_savings"])

    start = total_value(portfolio)
    weights = allocation_weights(portfolio)
    # same plan -> same seed -> same result (otherwise an unchanged portfolio shows a different success rate)
    rounded = {k: round(v, 4) for k, v in weights.items()}
    seed = seed_for(round(start), age, retire_age, monthly_saving, monthly_income, rounded)
    sim = monte_carlo(start, age, retire_age, monthly_saving * 12, monthly_income * 12, weights, seed=seed)
    summary = {k: v for k, v in sim.items() if k != "bands"}

    task = (
        f"Age now: {age}. Retirement age: {retire_age}. Money must last until age {PLAN_TO_AGE}.\n"
        f"Current portfolio value: EGP {start:,.0f}\n"
        f"Monthly savings: EGP {monthly_saving:,.0f}. Monthly income wanted in retirement: EGP {monthly_income:,.0f}\n"
        f"Risk level chosen: {user.get('risk_level')}\n"
        f"All amounts are in today's EGP (returns are after inflation).\n"
        f"Asset weights: {json.dumps({k: round(v, 3) for k, v in weights.items()})}\n"
        f"Simulation result ({RUNS} runs):\n{json.dumps(summary, indent=2)}\n\n"
        # the holdings, so it knows e.g. that TMGH is a real-estate company although its asset class is equity
        f"The investor's holdings:\n{summary_text(portfolio)}"
    )
    out = await agent().ainvoke({"messages": [{"role": "user", "content": task}]}, context=ctx)

    return {
        "analysis": out["messages"][-1].text,
        "language": ctx.language,
        "simulation": summary,
        "bands": sim["bands"],
        "retirement_age": retire_age,
        "explain": explain(sim, retire_age, monthly_income),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "agent": "retirement",
    }
