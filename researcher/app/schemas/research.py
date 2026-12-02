"""Research request body and the research note (the agents' structured output)."""

from pydantic import BaseModel, Field


class ResearchNote(BaseModel):
    has_useful_content: bool = Field(description="False if the pages had nothing useful about the topic")
    topic: str
    analysis: str
    sources: list[str] = Field(default_factory=list, description="URLs of the pages actually used")


class ResearchRequest(BaseModel):
    topic: str | None = None
    mode: str | None = None    # override RESEARCH_MODE for one request: "mcp" or "simple"
    run_id: str | None = None  # research run to report live steps to
