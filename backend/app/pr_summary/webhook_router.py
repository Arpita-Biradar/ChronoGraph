"""Pull request event summaries and optional publishing."""

import os

import httpx
from fastapi import APIRouter, Header, HTTPException
from starlette.concurrency import run_in_threadpool

from ..models.pr_schemas import PullRequestEvent, SummaryRequest
from .comment_builder import build_summary
from .github_client import get_pull_request_files, upsert_pr_comment
from .graph_loader import load_repository_graph

router = APIRouter(prefix="/api/pr-summary", tags=["PR summary"])


@router.post("/preview")
def preview_summary(request: SummaryRequest) -> dict:
    """Summarize supplied changes using an optional ChronoGraph graph."""
    return build_summary(request.files, request.graph)


@router.post("/webhook")
async def pull_request_event(
    event: PullRequestEvent,
    x_github_event: str | None = Header(default=None),
    publish_comment: bool = False,
) -> dict:
    """Summarize relevant events and publish when a token is configured."""
    if x_github_event not in {None, "pull_request"} or event.action not in {"opened", "reopened", "synchronize"}:
        return {"status": "ignored"}
    token = os.getenv("GITHUB_TOKEN")
    if publish_comment and not token:
        raise HTTPException(status_code=400, detail="GITHUB_TOKEN is required to publish comments")
    try:
        files = await get_pull_request_files(event.repository.full_name, event.number)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Could not retrieve pull request files") from exc
    try:
        graph = await run_in_threadpool(load_repository_graph, event.repository.full_name)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Could not load repository graph") from exc
    summary = build_summary(files, graph)
    if token or publish_comment:
        try:
            comment = await upsert_pr_comment(event.repository.full_name, event.number, summary["markdown"], token or "")
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Could not publish GitHub comment") from exc
        return {"status": "published", **summary, "comment": comment}
    return {"status": "summarized", **summary}
