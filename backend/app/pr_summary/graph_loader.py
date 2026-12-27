"""Load the same repository graphs used by the analysis endpoint."""

import json
import tempfile
from pathlib import Path

from ..ast_parser import ASTParser
from ..git_miner import GitMiner
from ..graph_builder import GraphBuilder


def load_repository_graph(repository: str) -> dict:
    """Use a matching demo cache or analyze a temporary shallow checkout."""
    # Import at call time because the application also registers this router.
    from ..main import _cached_demo_path, _remove_temp_directory

    url = f"https://github.com/{repository}"
    cached_path = _cached_demo_path(url)
    if cached_path is not None:
        try:
            with cached_path.open(encoding="utf-8") as cache_file:
                graph = json.load(cache_file)
            if isinstance(graph, dict) and isinstance(graph.get("nodes"), list) and isinstance(graph.get("edges"), list):
                return graph
        except (OSError, json.JSONDecodeError):
            pass

    temp_dir = tempfile.mkdtemp(prefix="chronograph-pr-")
    try:
        repo_path = GitMiner.clone_repo(url, str(Path(temp_dir) / "repository"))
        git_data = GitMiner.analyze_history(repo_path)
        ast_data = ASTParser().parse_repository(repo_path, list(git_data.get("files", {})))
        return GraphBuilder.build(git_data, ast_data, repo_path)
    finally:
        _remove_temp_directory(temp_dir)
