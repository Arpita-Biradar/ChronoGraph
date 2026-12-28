"""Compare baseline and GraphRAG retrieval on the checked-in repository graphs."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

# Small graph batches are often faster with fewer CPU threads.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.qa import GraphRAGRetriever, RepoQAEngine

EVAL_DIR = Path(__file__).resolve().parent
REPOS = ("ky", "flask", "click")
METHODS = ("baseline", "graphrag_naive", "graphrag_hybrid")
LABELS = {"baseline": "Baseline", "graphrag_naive": "GraphRAG (Naive 1-hop)",
          "graphrag_hybrid": "GraphRAG (Reranked Hybrid)"}


class HybridRetriever(GraphRAGRetriever):
    """Adapt the shared index to the answer engine for the hybrid experiment."""

    def __init__(self, base: GraphRAGRetriever) -> None:
        self.base = base
        self.last_result: dict = {}

    def retrieve_graphrag(self, query: str, graph_data: dict, top_k: int = 5, entry_k: int = 2) -> dict:
        self.last_result = self.base.retrieve_graphrag_reranked(query, graph_data, top_k=top_k, candidate_k=10)
        return self.last_result


def score(expected: list[str], retrieved: list[str], cited: list[str]) -> dict:
    """Score returned paths, retaining any citations outside the retrieved set."""
    expected_set, retrieved_set = set(expected), set(retrieved)
    hits = expected_set & retrieved_set
    hallucinated = sorted(set(cited) - retrieved_set)
    grounded_count = sum(path in retrieved_set for path in cited)
    return {
        "recall_at_5": len(hits) / len(expected_set) if expected_set else 0.0,
        "hit_at_5": bool(hits),
        "citation_groundedness": grounded_count / len(cited) if cited else None,
        "grounded_citations": grounded_count,
        "citation_count": len(cited),
        "hallucinated_paths": hallucinated,
    }


def summarize(rows: list[dict]) -> dict:
    count = len(rows)
    citations = sum(row["metrics"]["citation_count"] for row in rows)
    grounded = sum(row["metrics"]["grounded_citations"] for row in rows)
    return {
        "queries": count,
        "recall_at_5": sum(row["metrics"]["recall_at_5"] for row in rows) / count if count else 0.0,
        "hit_at_5": sum(row["metrics"]["hit_at_5"] for row in rows) / count if count else 0.0,
        "citation_groundedness": grounded / citations if citations else None,
        "queries_with_citations": sum(bool(row["cited_nodes"]) for row in rows),
        "hallucinated_citations": citations - grounded,
        "avg_latency_ms": sum(row["latency_ms"] for row in rows) / count if count else 0.0,
        "avg_prompt_tokens": sum(row["prompt_tokens"] for row in rows) / count if count else 0.0,
    }


def load_data() -> tuple[list[dict], dict[str, dict]]:
    dataset = json.loads((EVAL_DIR / "golden_dataset.json").read_text(encoding="utf-8"))
    graphs = {repo: json.loads((BACKEND / "cached_repos" / f"{repo}.json").read_text(encoding="utf-8")) for repo in REPOS}
    ids = {repo: {node["id"] for node in graph["nodes"]} for repo, graph in graphs.items()}
    seen = set()
    for item in dataset:
        if item["id"] in seen or item["repo"] not in ids or not item["question"].strip():
            raise ValueError(f"Invalid dataset item: {item['id']}")
        seen.add(item["id"])
        if not item["expected_nodes"] or not set(item["expected_nodes"]).issubset(ids[item["repo"]]):
            raise ValueError(f"Unknown or empty expected nodes: {item['id']}")
    return dataset, graphs


def run(use_embeddings: bool = True, use_llm: bool = True) -> dict:
    dataset, graphs = load_data()
    retriever = GraphRAGRetriever(use_embeddings=use_embeddings)
    engine = RepoQAEngine(retriever)
    hybrid_retriever = HybridRetriever(retriever)
    hybrid_engine = RepoQAEngine(hybrid_retriever)
    if not use_llm:
        engine.client = None
    hybrid_engine.client = engine.client
    results = []
    indexes = {}
    for repo, graph in graphs.items():
        # Index once per repository, outside the per-query latency measurement.
        retriever.build_index(graph)
        indexes[repo] = "faiss" if retriever._index is not None else "tfidf"
        for item in (entry for entry in dataset if entry["repo"] == repo):
            question_rows = []
            for method in METHODS:
                start = perf_counter()
                active_engine = hybrid_engine if method == "graphrag_hybrid" else engine
                mode = "baseline" if method == "baseline" else "graphrag"
                answer = active_engine.answer(item["question"], graph, top_k=5, entry_k=2, mode=mode)
                elapsed = (perf_counter() - start) * 1000
                metrics = score(item["expected_nodes"], answer["retrieved_nodes"], answer["cited_nodes"])
                row = {**item, "method": method, "answer": answer["answer"],
                                "retrieved_nodes": answer["retrieved_nodes"], "cited_nodes": answer["cited_nodes"],
                                "entry_nodes": answer["entry_nodes"], "expanded_nodes": answer["expanded_nodes"],
                                "answer_mode": answer["mode"], "prompt_tokens": answer["prompt_tokens"],
                                "latency_ms": elapsed, "metrics": metrics}
                if method == "graphrag_hybrid":
                    row["ranking"] = [{key: node[key] for key in ("id", "sim_score", "sim_norm", "hub_penalty", "is_1hop_neighbor", "final_score")}
                                      for node in hybrid_retriever.last_result["nodes"]]
                question_rows.append(row)
                results.append(row)
            baseline, naive, hybrid = (set(row["retrieved_nodes"]) for row in question_rows)
            expected = set(item["expected_nodes"])
            diagnostics = {"naive_dropped_expected_vs_baseline": sorted((baseline - naive) & expected),
                           "naive_added_expected_vs_baseline": sorted((naive - baseline) & expected),
                           "hybrid_recovered_expected_vs_naive": sorted((hybrid - naive) & expected),
                           "hybrid_dropped_expected_vs_naive": sorted((naive - hybrid) & expected)}
            for row in question_rows:
                row["comparison"] = diagnostics
    summary = {method: summarize([row for row in results if row["method"] == method]) for method in METHODS}
    comparisons = [row["comparison"] for row in results if row["method"] == "graphrag_hybrid"]
    diagnostic_totals = {key: sum(len(row[key]) for row in comparisons) for key in (
        "naive_dropped_expected_vs_baseline", "naive_added_expected_vs_baseline",
        "hybrid_recovered_expected_vs_naive", "hybrid_dropped_expected_vs_naive")}
    return {"settings": {"top_k": 5, "entry_k": 2, "candidate_k": 10, "indexes": indexes,
                         "hybrid_neighbor_bonus": 0.08, "hybrid_similarity": "candidate max normalization",
                         "hybrid_top_1_locked": True,
                         "llm_enabled": engine.client is not None,
                         "latency_scope": "retrieval and answer generation, excluding index construction",
                         "groundedness_scope": "returned citations; citation validation occurs in the answer engine"},
            "summary": summary, "comparison_totals": diagnostic_totals, "results": results}


def print_summary(summary: dict) -> None:
    print(f"{'Method':<28} {'Recall@5':>10} {'Hit@5':>10} {'Grounded':>10} {'Avg ms':>12} {'Avg tokens':>12} {'Halluc.':>9}")
    for method in METHODS:
        row = summary[method]
        grounded = row["citation_groundedness"]
        label = f"{grounded:.1%}" if grounded is not None else "N/A"
        print(f"{LABELS[method]:<28} {row['recall_at_5']:>10.1%} {row['hit_at_5']:>10.1%} {label:>10} "
              f"{row['avg_latency_ms']:>12.2f} {row['avg_prompt_tokens']:>12.1f} {row['hallucinated_citations']:>9}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tfidf", action="store_true", help="Force keyword retrieval")
    parser.add_argument("--offline", action="store_true", help="Disable OpenAI answers")
    args = parser.parse_args()
    result = run(use_embeddings=not args.tfidf, use_llm=not args.offline)
    (EVAL_DIR / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_summary(result["summary"])
    print("Expected-file changes (counts across questions):", result["comparison_totals"])
    print(f"Indexes: {result['settings']['indexes']}; LLM enabled: {result['settings']['llm_enabled']}")
    print(f"Full results: {EVAL_DIR / 'results.json'}")


if __name__ == "__main__":
    main()
