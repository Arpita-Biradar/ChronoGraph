"""Models for pull request summaries."""

from typing import Any

from pydantic import BaseModel, Field


class RepositoryIdentity(BaseModel):
    full_name: str


class PullRequestEvent(BaseModel):
    action: str
    number: int = Field(gt=0)
    repository: RepositoryIdentity


class ChangedFile(BaseModel):
    filename: str
    status: str = "modified"
    additions: int = 0
    deletions: int = 0
    patch: str | None = None
    previous_filename: str | None = None


class SummaryRequest(BaseModel):
    files: list[ChangedFile]
    graph: dict[str, Any] = Field(default_factory=dict)
