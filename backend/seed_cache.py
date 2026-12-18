"""Generate cached graph JSON for the built-in demo repositories."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

from app.ast_parser import ASTParser
from app.git_miner import GitMiner
from app.graph_builder import GraphBuilder
from app.main import DEMO_REPOSITORIES, _remove_temp_directory


BACKEND_DIR = Path(__file__).resolve().parent
CACHE_DIR = BACKEND_DIR / "cached_repos"


def seed_demo(demo: dict[str, str]) -> Path:
    """Clone, analyze, and save one demo graph, always removing the checkout."""
    temp_dir = tempfile.mkdtemp(prefix=f"codebase-time-machine-{demo['cache_file'][:-5]}-")
    repo_dir = str(Path(temp_dir) / "repository")
    try:
        repo_path = GitMiner.clone_repo(demo["repo_url"], repo_dir)
        git_data = GitMiner.analyze_history(repo_path)
        ast_data = ASTParser().parse_repository(repo_path, list(git_data.get("files", {})))
        graph_data = GraphBuilder.build(git_data, ast_data, repo_path)

        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        output_path = CACHE_DIR / demo["cache_file"]
        with output_path.open("w", encoding="utf-8", newline="\n") as output_file:
            json.dump(graph_data, output_file, ensure_ascii=False, separators=(",", ":"))
            output_file.write("\n")
        return output_path
    finally:
        _remove_temp_directory(temp_dir)


def main() -> None:
    failures: list[str] = []
    for demo in DEMO_REPOSITORIES:
        try:
            output_path = seed_demo(demo)
            with output_path.open("r", encoding="utf-8") as saved_file:
                verified = json.load(saved_file)
            print(
                f"{demo['name']}: saved {output_path.name} "
                f"({len(verified.get('nodes', []))} nodes, {len(verified.get('edges', []))} edges)"
            )
        except Exception as exc:
            failures.append(f"{demo['name']}: {exc}")
            print(f"FAILED {demo['name']}: {exc}")

    if failures:
        raise SystemExit("One or more demo caches could not be generated:\n" + "\n".join(failures))


if __name__ == "__main__":
    main()
