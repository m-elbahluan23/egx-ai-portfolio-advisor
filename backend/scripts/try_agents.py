"""Run each agent once on the local user's portfolio and print a short result (no graph, no saving).

Run inside the worker container:  docker compose exec worker uv run python -m scripts.try_agents
"""

import asyncio

from app.db import repo
from app.agents.judge import agent as judge
from app.agents.reporter import agent as reporter
from app.agents.retirement import agent as retirement
from app.agents.tagger import agent as tagger
from app.services.charts import build_charts
from app.core.config import LOCAL_USER_ID
from app.agents.context import AgentContext


async def main() -> None:
    symbols = repo.user_symbols(LOCAL_USER_ID)
    print(f"Portfolio symbols: {symbols}")

    tagged = await tagger.tag_missing(symbols)
    print(f"\n[tagger] tagged {len(tagged)}: {tagged}")
    for s in tagged[:3]:
        inst = repo.get_instrument(s)
        print(f"  {s}: {inst['instrument_type']} regions={inst['allocation_regions']} sectors={inst['allocation_sectors']}")

    portfolio = repo.load_portfolio(LOCAL_USER_ID)
    user = portfolio["user"]
    ctx = AgentContext(language=user.get("language") or "en", profile=user)

    charts = build_charts(portfolio, {})
    print(f"\n[charts] {len(charts)} charts: {list(charts)}")

    ret = await retirement.run(portfolio, ctx)
    print(f"\n[retirement] success rate {ret['simulation']['success_rate']}%, analysis {len(ret['analysis'])} chars")

    draft = await reporter.write(portfolio, ctx)
    print(f"\n[reporter] report {len(draft['content'])} chars, {len(draft['notes'])} research searches. First lines:")
    print("\n".join(draft["content"].splitlines()[:6]))

    verdict = await judge.evaluate(draft, ctx)
    if verdict:
        print(f"\n[judge] score {verdict.score:.0f}/100: {verdict.feedback}")
    else:
        print("\n[judge] no score (the judge failed)")


if __name__ == "__main__":
    asyncio.run(main())
