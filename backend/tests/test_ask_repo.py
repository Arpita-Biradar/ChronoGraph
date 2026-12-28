"""HTTP checks for the repository Q&A route."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app, _cached_qa_engine
from app.qa import GraphRAGRetriever, RepoQAEngine


def offline_engine() -> RepoQAEngine:
    engine = RepoQAEngine(GraphRAGRetriever(use_embeddings=False))
    engine.client = None
    return engine


class AskRepoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.engine_patch = patch("app.main.RepoQAEngine", side_effect=offline_engine)
        self.engine_patch.start()
        _cached_qa_engine.cache_clear()

    def tearDown(self) -> None:
        self.engine_patch.stop()
        _cached_qa_engine.cache_clear()
        self.client.close()

    def test_health_and_cached_graph(self) -> None:
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})
        response = self.client.post("/api/ask-repo", json={
            "repo_url": "https://github.com/sindresorhus/ky",
            "question": "Where does retry timing get calculated if a request fails?",
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["retrieval_mode"], "graphrag")
        self.assertTrue(data["retrieved_nodes"])
        self.assertTrue(set(data["cited_nodes"]).issubset(data["retrieved_nodes"]))

    def test_baseline_and_invalid_requests(self) -> None:
        graph = {"nodes": [{"id": "retry.py", "functions": ["retry"]}], "edges": []}
        response = self.client.post("/api/ask-repo", json={"graph_data": graph, "question": "retry", "mode": "baseline"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["retrieved_nodes"], ["retry.py"])
        self.assertEqual(data["expanded_nodes"], [])
        self.assertEqual(data["retrieval_mode"], "baseline")
        for body, status in [
            ({"question": "retry"}, 400),
            ({"repo_url": "https://github.com/example/unknown", "question": "retry"}, 404),
            ({"graph_data": {"nodes": "invalid"}, "question": "retry"}, 422),
            ({"graph_data": graph, "question": " "}, 422),
            ({"graph_data": graph, "question": "retry", "mode": "invalid"}, 422),
        ]:
            self.assertEqual(self.client.post("/api/ask-repo", json=body).status_code, status)


if __name__ == "__main__":
    unittest.main()
