"""TF-IDF retrieval with one-hop repository graph expansion."""

from __future__ import annotations

from collections import Counter
import math
import re

import networkx as nx


def _tokens(text: str) -> list[str]:
    """Split identifiers and paths into searchable words."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", text)
    return re.findall(r"[a-z0-9]+", text.lower())


def _document(node: dict) -> str:
    parts = [str(node["id"])]
    for key in ("classes", "functions", "internal_imports"):
        values = node.get(key) or []
        if isinstance(values, list):
            parts.extend(str(value) for value in values)
    snippet = str(node.get("code_snippet") or "")
    parts.append("\n".join(snippet.splitlines()[:80]))
    return "\n".join(parts)


class GraphRAGRetriever:
    """Index nodes in memory and optionally expand results through graph edges."""

    def __init__(self) -> None:
        self._nodes: list[dict] = []
        self._idf: dict[str, float] = {}
        self._vectors: list[dict[str, float]] = []
        self._graph_data: dict | None = None

    def build_index(self, graph_data: dict) -> None:
        """Replace the in-memory, pure-Python TF-IDF index."""
        self._graph_data = graph_data
        self._nodes = []
        seen = set()
        for node in graph_data.get("nodes", []):
            if isinstance(node, dict) and isinstance(node.get("id"), str) and node["id"] not in seen:
                self._nodes.append(node)
                seen.add(node["id"])
        counts = [Counter(_tokens(_document(node))) for node in self._nodes]
        frequency = Counter(term for count in counts for term in count)
        self._idf = {term: math.log((1 + len(counts)) / (1 + freq)) + 1 for term, freq in frequency.items()}
        self._vectors = [self._tfidf(count) for count in counts]

    def _tfidf(self, counts: Counter) -> dict[str, float]:
        weights = {term: (1 + math.log(count)) * self._idf[term] for term, count in counts.items() if term in self._idf}
        norm = math.sqrt(sum(value * value for value in weights.values()))
        return {term: value / norm for term, value in weights.items()} if norm else {}

    def _rank(self, query: str, top_k: int) -> list[dict]:
        return [node for node, _ in self._rank_scored(query, top_k)]

    def _rank_scored(self, query: str, top_k: int) -> list[tuple[dict, float]]:
        """Return positive TF-IDF cosine scores."""
        if top_k <= 0 or not self._nodes or not query.strip():
            return []
        query_vector = self._tfidf(Counter(_tokens(query)))
        scores = [sum(weight * vector.get(term, 0) for term, weight in query_vector.items()) for vector in self._vectors]
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], self._nodes[i]["id"]))
        return [(self._nodes[i], scores[i]) for i in ranked[:top_k] if scores[i] > 0]

    def retrieve_baseline(self, query: str, top_k: int = 5) -> list[dict]:
        """Return similarity matches without graph expansion."""
        return self._rank(query, top_k)

    def ensure_index(self, graph_data: dict) -> None:
        """Reuse the index when the same graph object is queried again."""
        if self._graph_data is not graph_data:
            self.build_index(graph_data)

    @staticmethod
    def _context_graph(graph_data: dict, by_id: dict[str, dict]) -> nx.DiGraph:
        graph = nx.DiGraph()
        for edge in graph_data.get("edges", []):
            if not isinstance(edge, dict):
                continue
            kinds = set(edge.get("types") or []) | {edge.get("type")}
            source, target = edge.get("source"), edge.get("target")
            if kinds.intersection({"import", "temporal"}) and source in by_id and target in by_id:
                graph.add_edge(source, target, relevance=2 if "import" in kinds else 1)
        return graph

    def retrieve_graphrag(self, query: str, graph_data: dict, top_k: int = 5, entry_k: int = 2) -> dict:
        """Return seed nodes followed by ranked incoming and outgoing neighbors."""
        self.ensure_index(graph_data)
        if top_k <= 0 or entry_k <= 0:
            return {"nodes": [], "entry_nodes": [], "expanded_nodes": []}
        seeds = self._rank(query, min(entry_k, top_k))
        by_id = {node["id"]: node for node in self._nodes}
        graph = self._context_graph(graph_data, by_id)
        seed_ids = [node["id"] for node in seeds]
        relevance: dict[str, int] = {}
        for seed in seed_ids:
            if seed not in graph:
                continue
            for neighbor in set(graph.successors(seed)) | set(graph.predecessors(seed)):
                if neighbor in seed_ids:
                    continue
                weight = max(graph.get_edge_data(seed, neighbor, {}).get("relevance", 0),
                             graph.get_edge_data(neighbor, seed, {}).get("relevance", 0))
                relevance[neighbor] = relevance.get(neighbor, 0) + weight

        def neighbor_rank(path: str) -> tuple:
            try:
                hotspot = float(by_id[path].get("hotspot_score") or 0)
                if not math.isfinite(hotspot):
                    hotspot = 0
            except (ValueError, TypeError, OverflowError):
                hotspot = 0
            return (-relevance[path], -hotspot, path)

        expanded = sorted(relevance, key=neighbor_rank)[:max(0, top_k - len(seeds))]
        return {"nodes": seeds + [by_id[path] for path in expanded],
                "entry_nodes": seed_ids, "expanded_nodes": expanded}

    def retrieve_graphrag_reranked(self, query: str, graph_data: dict, top_k: int = 5,
                                   candidate_k: int = 10) -> dict:
        """Normalize similarity, boost neighbors slightly, and lock the best match first."""
        self.ensure_index(graph_data)
        if top_k <= 0 or candidate_k <= 0:
            return {"nodes": [], "entry_nodes": [], "expanded_nodes": []}
        # Score all indexed nodes so neighbors outside the initial candidate pool retain
        # their actual similarity scores. Repository graphs are bounded in size.
        ranked = self._rank_scored(query, len(self._nodes))
        candidates = {node["id"]: score for node, score in ranked[:candidate_k]}
        seeds = [node["id"] for node, _ in ranked[:min(2, candidate_k)]]
        if not seeds:
            return {"nodes": [], "entry_nodes": [], "expanded_nodes": []}
        scores = {node["id"]: score for node, score in ranked}
        by_id = {node["id"]: node for node in self._nodes}
        graph = self._context_graph(graph_data, by_id)
        neighbors: set[str] = set()
        for seed in seeds:
            if seed in graph:
                neighbors.update(graph.predecessors(seed))
                neighbors.update(graph.successors(seed))
        neighbors.difference_update(seeds)
        for path in neighbors:
            # TF-IDF omits zero-score matches from its ranking.
            candidates.setdefault(path, scores.get(path, 0.0))

        max_sim = max(candidates.values(), default=0.0)
        scored = []
        for path, sim_score in candidates.items():
            is_neighbor = path in neighbors
            sim_norm = sim_score / max_sim if max_sim > 0 else 0.0
            final_score = sim_norm + (0.08 if is_neighbor else 0.0)
            scored.append({**by_id[path], "sim_score": sim_score, "sim_norm": sim_norm, "hub_penalty": 0.0,
                           "is_1hop_neighbor": is_neighbor, "final_score": final_score})
        scored.sort(key=lambda node: (-node["final_score"], -node["sim_score"], node["id"]))
        # The best semantic match keeps slot one even when a neighbor scores higher.
        selected = ([node for node in scored if node["id"] == seeds[0]]
                    + [node for node in scored if node["id"] != seeds[0]])[:top_k]
        return {"nodes": selected, "entry_nodes": seeds,
                "expanded_nodes": [node["id"] for node in selected if node["is_1hop_neighbor"]]}
