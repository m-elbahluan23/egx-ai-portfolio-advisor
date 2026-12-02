"""Prompts as Markdown files, one next to each agent (agents/<name>/prompt.md).

{today} and {short_date} are filled in at run time.
"""

from datetime import datetime
from pathlib import Path

AGENTS_DIR = Path(__file__).parent


def load_prompt(name: str) -> str:
    now = datetime.now()
    text = (AGENTS_DIR / name / "prompt.md").read_text(encoding="utf-8").strip()
    return text.replace("{today}", now.strftime("%B %d, %Y")).replace("{short_date}", now.strftime("%b %d"))
