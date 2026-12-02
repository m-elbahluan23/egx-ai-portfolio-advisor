"""Agent prompts and dynamic system prompts (context engineering).

Each agent's prompt is a Markdown file next to its code (agents/<name>/prompt.md, text only).
load_prompt("reporter") reads agents/reporter/prompt.md and fills in shared files such as
{{advice_rules}} (agents/advice_rules.md). language_rule() is added to prompts whose
answer the investor reads, so it comes out in their chosen language.

Instead of gluing strings together before each call, every agent gets one
@dynamic_prompt middleware that builds its system prompt from the runtime context
(agents/context.py) at the moment the model is called:

    prompt file  +  language rule  +  investor profile  +  previous analysis
    (text only)     (ctx.language)    (ctx.profile)        (ctx.previous, long-term memory)

compose() is a plain function too, so the judge can see the exact instructions the reporter got.
"""

from functools import lru_cache
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, ModelRequest, dynamic_prompt

from app.agents.context import AgentContext
from app.services.portfolio import profile_text

AGENTS_DIR = Path(__file__).parent


SHARED = {  # {{name}} in a prompt file is replaced by this file (one copy of rules several agents follow)
    "advice_rules": AGENTS_DIR / "advice_rules.md",  # reporter and retirement follow them, the judge checks them
}


@lru_cache
def load_prompt(name: str) -> str:
    text = (AGENTS_DIR / name / "prompt.md").read_text(encoding="utf-8").strip()
    for key, path in SHARED.items():
        text = text.replace("{{" + key + "}}", path.read_text(encoding="utf-8").strip())
    return text


def language_rule(lang: str) -> str:
    """Extra instruction for the user's chosen language."""
    if lang == "ar":
        return (
            "LANGUAGE: Write the whole answer in clear Modern Standard Arabic, simple enough for a "
            "non-expert. Translate the section headings into Arabic too. Keep stock tickers (like COMI) "
            "and company names in English. Write amounts with Western digits followed by the word جنيه, "
            "for example 12,345 جنيه."
        )
    return "LANGUAGE: Write the whole answer in English."


def previous_text(previous: dict) -> str:
    """The last analysis from long-term memory, and what to do with it."""
    recs = "\n".join(f"- {r}" for r in previous.get("recommendations", [])) or "- (none saved)"
    return (
        f"PREVIOUS ANALYSIS ({previous.get('date', '?')[:10]}) from the investor's history. "
        f"Recommendations given then:\n{recs}\n\n"
        "Add a section \"## Since Your Last Analysis\" right after the Executive Summary. Use only the numbers "
        "under CHANGES SINCE THE LAST ANALYSIS in the data (they are already calculated). Say a recommendation "
        "was followed only if one of those changes clearly matches it (for example \"reduce TMGH\" and TMGH's "
        "share went down). If none matches, say it is not clear yet. Do not guess why things changed."
    )


def compose(name: str, ctx: AgentContext | None, *, profile: bool = False, previous: bool = False,
            language: bool = True) -> str:
    ctx = ctx or AgentContext()
    parts = [load_prompt(name)]
    if language:
        parts.append(language_rule(ctx.language))
    if profile and ctx.profile:
        parts.append(profile_text(ctx.profile))
    if previous and ctx.previous:
        parts.append(previous_text(ctx.previous))
    return "\n\n".join(parts)


def system_prompt(name: str, *, profile: bool = False, previous: bool = False,
                  language: bool = True) -> AgentMiddleware:
    """A middleware that sets the system prompt of agent `name` from its runtime context."""

    def build(request: ModelRequest) -> str:
        return compose(name, request.runtime.context, profile=profile, previous=previous, language=language)

    build.__name__ = f"{name}_prompt"  # middleware names must be unique inside one agent
    return dynamic_prompt(build)
