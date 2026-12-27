"""Tests for GitHub PR comment publishing."""

import unittest
from unittest.mock import patch

import httpx

from app.pr_summary.github_client import COMMENT_MARKER, upsert_pr_comment


class CommentPublishingTests(unittest.IsolatedAsyncioTestCase):
    async def run_upsert(self, comments):
        requests = []

        def handle(request):
            requests.append(request)
            if request.method == "GET":
                return httpx.Response(200, json=comments)
            return httpx.Response(200, json={"id": 42, "body": "saved"})

        client_class = httpx.AsyncClient
        transport = httpx.MockTransport(handle)
        with patch("app.pr_summary.github_client.httpx.AsyncClient",
                   side_effect=lambda **kwargs: client_class(transport=transport, **kwargs)):
            result = await upsert_pr_comment("owner/repo", 7, "Summary", "test-token")
        return result, requests

    async def test_creates_comment_when_marker_absent(self):
        result, requests = await self.run_upsert([{"id": 1, "body": "Other comment"}])
        self.assertEqual(result["id"], 42)
        self.assertEqual([request.method for request in requests], ["GET", "POST"])
        self.assertEqual(requests[1].url.path, "/repos/owner/repo/issues/7/comments")
        self.assertIn(COMMENT_MARKER.encode(), requests[1].content)

    async def test_updates_marked_comment(self):
        result, requests = await self.run_upsert([{"id": 13, "body": COMMENT_MARKER + "\nOld"}])
        self.assertEqual(result["id"], 42)
        self.assertEqual([request.method for request in requests], ["GET", "PATCH"])
        self.assertEqual(requests[1].url.path, "/repos/owner/repo/issues/comments/13")
        self.assertIn(COMMENT_MARKER.encode(), requests[1].content)
