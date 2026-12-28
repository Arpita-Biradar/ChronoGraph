"""Local tests for graph retrieval and grounded answers."""

import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from app.qa import GraphRAGRetriever, RepoQAEngine


class GraphQATests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = {
            "nodes": [
                {"id": "retry.py", "functions": ["retryRequest"], "code_snippet": "def retryRequest(): pass"},
                {"id": "client.py", "classes": ["Client"], "hotspot_score": 5},
                {"id": "delay.py", "hotspot_score": 9},
                {"id": "other.py"},
            ],
            "edges": [
                {"source": "client.py", "target": "retry.py", "type": "import"},
                {"source": "retry.py", "target": "delay.py", "type": "temporal"},
                {"source": "retry.py", "target": "other.py", "type": "other"},
            ],
        }
        self.retriever = GraphRAGRetriever(use_embeddings=False)
        self.retriever.build_index(self.graph)

    def test_baseline_and_bidirectional_expansion(self) -> None:
        self.assertEqual([n["id"] for n in self.retriever.retrieve_baseline("retryRequest")], ["retry.py"])
        result = self.retriever.retrieve_graphrag("retryRequest", self.graph, 3, 1)
        self.assertEqual(result["entry_nodes"], ["retry.py"])
        self.assertEqual(result["expanded_nodes"], ["client.py", "delay.py"])
        self.assertEqual([n["id"] for n in result["nodes"]], ["retry.py", "client.py", "delay.py"])

    def test_empty_and_rebuilt_index(self) -> None:
        self.assertEqual(self.retriever.retrieve_baseline("unmatched"), [])
        self.assertEqual(self.retriever.retrieve_graphrag("retry", {"nodes": [], "edges": []})["nodes"], [])

    def test_hybrid_normalizes_and_locks_best_match(self) -> None:
        graph = {
            "nodes": [{"id": "a.py"}, {"id": "b.py"}, {"id": "types/common.py"}, {"id": "neighbor.py"}],
            "edges": [{"source": "neighbor.py", "target": "a.py", "type": "import"},
                      {"source": "b.py", "target": "types/common.py", "type": "temporal"}],
        }
        self.retriever.build_index(graph)
        ranked = list(zip(graph["nodes"], [0.9, 0.89, 0.88, 0.6]))
        with patch.object(self.retriever, "_rank_scored", return_value=ranked):
            result = self.retriever.retrieve_graphrag_reranked("query", graph, top_k=4, candidate_k=2)
        nodes = {node["id"]: node for node in result["nodes"]}
        self.assertEqual(result["entry_nodes"], ["a.py", "b.py"])
        self.assertEqual(result["nodes"][0]["id"], "a.py")
        self.assertAlmostEqual(nodes["neighbor.py"]["final_score"], 0.6 / 0.9 + 0.08)
        self.assertAlmostEqual(nodes["types/common.py"]["final_score"], 0.88 / 0.9 + 0.08)
        self.assertEqual(nodes["types/common.py"]["hub_penalty"], 0.0)
        self.assertEqual(result["expanded_nodes"], ["types/common.py", "neighbor.py"])
        self.assertNotIn("final_score", graph["nodes"][0])

    def test_fallback_and_llm_validation(self) -> None:
        engine = RepoQAEngine(self.retriever)
        engine.client = None
        result = engine.answer("retryRequest", self.graph)
        self.assertEqual(result["mode"], "fallback")
        self.assertEqual(result["cited_nodes"], result["retrieved_nodes"])
        self.assertIn("retry.py", result["answer"])
        engine.client = MagicMock()
        response = engine.client.chat.completions.create.return_value
        response.usage.prompt_tokens = 42
        response.choices[0].message.content = json.dumps({"answer": "See retry.py", "cited_nodes": ["retry.py"]})
        result = engine.answer("retryRequest", self.graph)
        self.assertEqual((result["mode"], result["prompt_tokens"]), ("llm", 42))
        response.choices[0].message.content = json.dumps({"answer": "Unknown", "cited_nodes": ["missing.py"]})
        self.assertEqual(engine.answer("retryRequest", self.graph)["mode"], "fallback")
        engine.client.chat.completions.create.side_effect = RuntimeError("offline")
        self.assertEqual(engine.answer("retryRequest", self.graph)["mode"], "fallback")

    def test_cached_graph(self) -> None:
        path = Path(__file__).resolve().parents[1] / "cached_repos" / "click.json"
        graph = json.loads(path.read_text(encoding="utf-8"))
        result = self.retriever.retrieve_graphrag("command line arguments", graph)
        self.assertTrue(result["nodes"])
        self.assertLessEqual(len(result["nodes"]), 5)


if __name__ == "__main__":
    unittest.main()
