"""Read pull request changes and publish summary comments through GitHub."""

import re

import httpx

from ..models.pr_schemas import ChangedFile


COMMENT_MARKER = "<!-- chronograph-pr-summary -->"


def _validate_pull_request(repository: str, number: int) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Expected an owner/repository name")
    if any(part in {".", ".."} for part in repository.split("/")) or number < 1:
        raise ValueError("Invalid pull request identity")


async def get_pull_request_files(repository: str, number: int) -> list[ChangedFile]:
    """Fetch up to GitHub's documented 3,000-file listing limit."""
    _validate_pull_request(repository, number)

    files: list[ChangedFile] = []
    async with httpx.AsyncClient(
        base_url="https://api.github.com",
        timeout=20,
        headers={"Accept": "application/vnd.github+json"},
    ) as client:
        for page in range(1, 31):
            response = await client.get(
                f"/repos/{repository}/pulls/{number}/files",
                params={"per_page": 100, "page": page},
            )
            response.raise_for_status()
            items = response.json()
            files.extend(ChangedFile.model_validate(item) for item in items)
            if len(items) < 100:
                break
    return files


async def upsert_pr_comment(repo_full_name: str, pr_number: int, body: str, token: str) -> dict:
    """Create or update the marked summary comment on a pull request."""
    _validate_pull_request(repo_full_name, pr_number)
    if not token:
        raise ValueError("A GitHub token is required")
    if COMMENT_MARKER not in body:
        body = f"{COMMENT_MARKER}\n{body}"

    comments_path = f"/repos/{repo_full_name}/issues/{pr_number}/comments"
    async with httpx.AsyncClient(
        base_url="https://api.github.com",
        timeout=20,
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}"},
    ) as client:
        page = 1
        while True:
            response = await client.get(comments_path, params={"per_page": 100, "page": page})
            response.raise_for_status()
            comments = response.json()
            for comment in comments:
                if COMMENT_MARKER in (comment.get("body") or ""):
                    response = await client.patch(
                        f"/repos/{repo_full_name}/issues/comments/{comment['id']}",
                        json={"body": body},
                    )
                    response.raise_for_status()
                    return response.json()
            if len(comments) < 100:
                break
            page += 1
        response = await client.post(comments_path, json={"body": body})
        response.raise_for_status()
        return response.json()
