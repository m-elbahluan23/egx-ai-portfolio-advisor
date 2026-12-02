"""The data that flows through the analysis graph. Each node returns only the keys it changes."""

import operator
from typing import Annotated, TypedDict


class AnalysisState(TypedDict, total=False):
    job_id: str
    user_id: str
    status: str                  # running -> completed / failed (or "missing": job not found)
    started_at: float            # wall-clock seconds, for the duration in the summary
    symbols: list[str]
    tagged: list[str]
    prices_updated: int
    portfolio: dict              # user + accounts + positions, loaded after prices are updated
    previous: dict | None        # the last analysis, from long-term memory

    # report branch (report <-> judge loop)
    report: dict | None          # latest draft: content, instructions, task, notes
    report_attempts: int
    judge: dict | None           # {"score", "feedback"} for the latest draft
    report_payload: dict | None  # what is saved and shown

    # the two other branches
    charts: dict | None
    retirement: dict | None

    # several branches can add errors at the same time, so lists are joined (operator.add)
    errors: Annotated[list[str], operator.add]
