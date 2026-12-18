"""Build a JSON-friendly dependency and temporal graph for the frontend."""

from __future__ import annotations

from pathlib import Path

import networkx as nx


class GraphBuilder:
    """Combine Git history and parsed syntax data into a directed graph."""

    MAX_NODES = 60

    @classmethod
    def build(cls, git_data: dict, ast_data: dict, repo_path: str) -> dict:
        graph = nx.DiGraph()
        git_files = git_data.get("files", {}) or {}

        all_paths = sorted(set(git_files) | set(ast_data))
        max_loc = max((int((ast_data.get(path) or {}).get("loc", 0) or 0) for path in all_paths), default=0)
        max_bug_fixes = max(
            (int((git_files.get(path) or {}).get("bug_fix_count", 0) or 0) for path in all_paths),
            default=0,
        )

        for path in all_paths:
            git_info = git_files.get(path) or {}
            ast_info = ast_data.get(path) or {}
            loc = int(ast_info.get("loc", 0) or 0)
            bug_fix_count = int(git_info.get("bug_fix_count", 0) or 0)
            normalized_loc = loc / max_loc if max_loc else 0.0
            normalized_bug_fixes = bug_fix_count / max_bug_fixes if max_bug_fixes else 0.0
            hotspot_score = round(100 * (0.4 * normalized_loc + 0.6 * normalized_bug_fixes), 2)
            author_counts = git_info.get("author_commit_counts") or {}
            commit_count = int(git_info.get("commit_count", 0) or 0)
            if isinstance(author_counts, dict) and author_counts:
                dominant_author_commits = max(int(count or 0) for count in author_counts.values())
            else:
                authors = list(git_info.get("authors", []) or [])
                dominant_author_commits = commit_count if len(authors) == 1 else 0
            bus_factor_risk = (
                commit_count >= 5 and commit_count > 0
                and dominant_author_commits / commit_count >= 0.85
            )

            graph.add_node(
                path,
                loc=loc,
                functions=list(ast_info.get("functions", []) or []),
                classes=list(ast_info.get("classes", []) or []),
                internal_imports=list(ast_info.get("internal_imports", []) or []),
                commit_count=commit_count,
                bug_fix_count=bug_fix_count,
                last_modified=git_info.get("last_modified"),
                authors=list(git_info.get("authors", []) or []),
                recent_commits=list(git_info.get("recent_commits", []) or [])[:5],
                hotspot_score=hotspot_score,
                bus_factor_risk=bus_factor_risk,
                blast_radius=[],
            )

        for path, ast_info in ast_data.items():
            for imported_path in ast_info.get("internal_imports", []) or []:
                if path in graph and imported_path in graph:
                    if graph.has_edge(path, imported_path):
                        graph[path][imported_path].setdefault("types", ["import"]).append("import")
                    else:
                        graph.add_edge(path, imported_path, type="import")

        for pair in git_data.get("temporal_coupling", []) or []:
            source = pair.get("source")
            target = pair.get("target")
            if source not in graph or target not in graph or source == target:
                continue
            co_changes = int(pair.get("co_changes", 0) or 0)
            for left, right in ((source, target), (target, source)):
                if graph.has_edge(left, right):
                    edge = graph[left][right]
                    edge.setdefault("types", [edge.get("type", "import")]).append("temporal")
                    edge["temporal_co_changes"] = co_changes
                else:
                    graph.add_edge(left, right, type="temporal", co_changes=co_changes)

        # Rank by both graph connectivity and observed development activity.
        if len(graph) > cls.MAX_NODES:
            def rank(path: str) -> tuple[float, str]:
                attrs = graph.nodes[path]
                active = attrs["commit_count"] + attrs["bug_fix_count"]
                return (graph.degree(path) * 2 + active + attrs["hotspot_score"] / 100, path)

            retained = set(sorted(graph.nodes, key=rank, reverse=True)[: cls.MAX_NODES])
            graph = graph.subgraph(retained).copy()

        import_graph = nx.DiGraph()
        import_graph.add_nodes_from(graph.nodes)
        for source, target, attrs in graph.edges(data=True):
            edge_types = attrs.get("types", [attrs.get("type")])
            if "import" in edge_types:
                import_graph.add_edge(source, target)

        raw_cycles = list(nx.simple_cycles(import_graph))
        canonical_cycles = set()
        for cycle in raw_cycles:
            rotations = [cycle[index:] + cycle[:index] for index in range(len(cycle))]
            canonical_cycles.add(tuple(min(rotations)))
        circular_dependencies = [
            list(cycle)
            for cycle in sorted(canonical_cycles, key=lambda item: (len(item), item))[:10]
        ]

        for path in graph.nodes:
            graph.nodes[path]["blast_radius"] = sorted(nx.descendants(import_graph, path))
            graph.nodes[path]["code_snippet"] = cls._read_snippet(repo_path, path)

        nodes = [{"id": path, **dict(attrs)} for path, attrs in sorted(graph.nodes(data=True))]
        edges = [
            {"source": source, "target": target, **dict(attrs)}
            for source, target, attrs in sorted(graph.edges(data=True))
        ]
        bus_factor_files = sorted(
            path for path, attrs in graph.nodes(data=True) if attrs.get("bus_factor_risk")
        )
        average_hotspot = (
            sum(attrs["hotspot_score"] for _, attrs in graph.nodes(data=True)) / len(nodes)
            if nodes else 0.0
        )
        health_score = max(0, min(100, round(
            100
            - min(25, len(circular_dependencies) * 5)
            - min(32, len(bus_factor_files) * 8)
            - average_hotspot * 0.25
        )))
        return {
            "nodes": nodes,
            "edges": edges,
            "timeline_snapshots": git_data.get("timeline_snapshots", []) or [],
            "summary_stats": {
                "file_count": len(nodes),
                "edge_count": len(edges),
                "import_edge_count": sum(
                    1 for _, _, attrs in graph.edges(data=True)
                    if "import" in attrs.get("types", [attrs.get("type")])
                ),
                "temporal_edge_count": sum(
                    1 for _, _, attrs in graph.edges(data=True)
                    if "temporal" in attrs.get("types", [attrs.get("type")])
                ),
                "average_hotspot_score": round(
                    sum(attrs["hotspot_score"] for _, attrs in graph.nodes(data=True)) / len(nodes), 2
                ) if nodes else 0.0,
                "circular_dependencies": circular_dependencies,
                "bus_factor_files": bus_factor_files,
                "health_score": health_score,
                "snapshot_count": len(git_data.get("timeline_snapshots", []) or []),
            },
        }

    @staticmethod
    def _read_snippet(repo_path: str, file_path: str) -> str:
        """Read at most 350 source lines, keeping invalid UTF-8 bytes replaceable."""
        root = Path(repo_path).resolve()
        try:
            source_path = (root / file_path).resolve()
            source_path.relative_to(root)
            with source_path.open("r", encoding="utf-8", errors="replace") as source_file:
                return "".join(source_file.readlines()[:350])
        except (OSError, ValueError):
            return ""
