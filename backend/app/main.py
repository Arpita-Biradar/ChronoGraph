"""FastAPI entry point for Codebase Time-Machine."""

from __future__ import annotations

import shutil
import inspect
import json
import gc
import os
import stat
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from .ast_parser import ASTParser
from .git_miner import GitMiner
from .graph_builder import GraphBuilder
from .qa import RepoQAEngine
from .pr_summary.webhook_router import router as pr_summary_router

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

from .ai_copilot import AICopilot


def _restore_write_permission(function, path: str, error) -> None:
    """Make read-only entries writable and retry transient Windows file locks."""
    for attempt in range(6):
        try:
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
        except FileNotFoundError:
            return
        try:
            function(path)
            return
        except OSError:
            if attempt == 5:
                raise
            time.sleep(0.25)


def _remove_temp_directory(path: str) -> None:
    """Remove a checkout, retrying read-only files (notably Windows .git files)."""
    # GitPython's object database may hold temporary pack/index references until GC.
    gc.collect()
    if "onexc" in inspect.signature(shutil.rmtree).parameters:
        shutil.rmtree(path, onexc=_restore_write_permission)
    else:
        def legacy_handler(function, failed_path, _exc_info):
            _restore_write_permission(function, failed_path, _exc_info)

        shutil.rmtree(path, onerror=legacy_handler)


app = FastAPI(title="Codebase Time-Machine")
app.include_router(pr_summary_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

CACHE_DIR = Path(__file__).resolve().parents[1] / "cached_repos"
DEMO_REPOSITORIES = [
    {
        "name": "sindresorhus/ky",
        "repo_url": "https://github.com/sindresorhus/ky",
        "description": "Tiny & elegant HTTP client for browsers & Node",
        "cache_file": "ky.json",
    },
    {
        "name": "pallets/click",
        "repo_url": "https://github.com/pallets/click",
        "description": "Composable command line interface toolkit",
        "cache_file": "click.json",
    },
    {
        "name": "pallets/flask",
        "repo_url": "https://github.com/pallets/flask",
        "description": "A lightweight WSGI web application framework",
        "cache_file": "flask.json",
    },
]


class AnalyzeRequest(BaseModel):
    repo_url: str


class ExplainNodeRequest(BaseModel):
    node: dict[str, Any]
    neighbors: list[dict[str, Any]]


class SimulateChangeRequest(BaseModel):
    target_node: dict[str, Any]
    proposed_change: str
    downstream_nodes: list[dict[str, Any]]


class GenerateTourRequest(BaseModel):
    graph_data: dict[str, Any]


class AskRepoRequest(BaseModel):
    repo_url: str | None = None
    graph_data: dict[str, Any] | None = None
    question: str
    mode: Literal["graphrag", "baseline"] = "graphrag"


class AskRepoResponse(BaseModel):
    answer: str
    cited_nodes: list[str]
    retrieved_nodes: list[str]
    entry_nodes: list[str]
    expanded_nodes: list[str]
    prompt_tokens: int
    latency_ms: float
    mode: Literal["llm", "fallback"]
    retrieval_mode: Literal["graphrag", "baseline"]


ai_copilot = AICopilot()
_demo_qa_lock = Lock()


@lru_cache(maxsize=1)
def _cached_qa_engine(path: Path, modified_ns: int) -> tuple[dict, RepoQAEngine]:
    """Retain only the most recently requested demo index and graph."""
    with path.open("r", encoding="utf-8") as cache_file:
        graph = json.load(cache_file)
    engine = RepoQAEngine()
    engine.retriever.build_index(graph)
    return graph, engine


def _cached_demo_path(repo_url: str) -> Path | None:
    candidate = repo_url.strip().lower()
    if candidate.startswith("git@github.com:"):
        candidate = "https://github.com/" + candidate.split(":", 1)[1]
    parsed = urlparse(candidate)
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/").removesuffix(".git")
    canonical = f"{host}{path}".lower()
    for demo in DEMO_REPOSITORIES:
        demo_url = urlparse(demo["repo_url"])
        if canonical == f"{demo_url.netloc.lower()}{demo_url.path}".lower():
            cache_path = CACHE_DIR / demo["cache_file"]
            if cache_path.is_file():
                return cache_path
    return None


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/explain-node")
def explain_node(request: ExplainNodeRequest) -> dict[str, Any]:
    return ai_copilot.explain_node(request.node, request.neighbors)


@app.post("/api/simulate-change")
def simulate_change(request: SimulateChangeRequest) -> dict[str, Any]:
    return ai_copilot.simulate_change(
        request.target_node,
        request.proposed_change,
        request.downstream_nodes,
    )


@app.post("/api/generate-tour")
def generate_tour(request: GenerateTourRequest) -> dict[str, Any]:
    return ai_copilot.generate_tour(request.graph_data)


@app.get("/api/demos")
def demos() -> list[dict[str, str]]:
    return [
        {key: value for key, value in demo.items() if key != "cache_file"}
        for demo in DEMO_REPOSITORIES
        if (CACHE_DIR / demo["cache_file"]).is_file()
    ]


@app.post("/api/ask-repo", response_model=AskRepoResponse)
def ask_repo(request: AskRepoRequest) -> dict[str, Any]:
    """Answer using a supplied graph or one of the cached demo graphs."""
    started = time.perf_counter()
    if not request.question.strip():
        raise HTTPException(status_code=422, detail="Question must not be blank")

    graph = request.graph_data
    if graph is None:
        if not request.repo_url:
            raise HTTPException(status_code=400, detail="Provide graph_data or a cached repo_url")
        try:
            path = _cached_demo_path(request.repo_url)
        except ValueError:
            path = None
        if path is None:
            raise HTTPException(status_code=404, detail="No cached graph for this repository")
        try:
            with _demo_qa_lock:
                graph, engine = _cached_qa_engine(path, path.stat().st_mtime_ns)
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=503, detail="Cached graph unavailable") from exc
    else:
        nodes = graph.get("nodes")
        edges = graph.get("edges", [])
        if not isinstance(nodes, list) or any(
            not isinstance(node, dict) or not isinstance(node.get("id"), str) for node in nodes
        ):
            raise HTTPException(status_code=422, detail="graph_data.nodes must contain nodes with string IDs")
        if not isinstance(edges, list) or any(
            not isinstance(edge, dict)
            or not isinstance(edge.get("source"), str)
            or not isinstance(edge.get("target"), str)
            or not isinstance(edge.get("types", []), list)
            or any(not isinstance(kind, str) for kind in edge.get("types", []))
            or not isinstance(edge.get("type", ""), str)
            for edge in edges
        ):
            raise HTTPException(status_code=422, detail="graph_data.edges must contain valid edge records")
        engine = RepoQAEngine()

    result = engine.answer(request.question, graph, mode=request.mode)
    return {**result, "latency_ms": (time.perf_counter() - started) * 1000, "retrieval_mode": request.mode}


@app.post("/api/analyze")
def analyze(request: AnalyzeRequest) -> dict:
    """Analyze a repository and collect temporary objects after processing."""
    try:
        return _analyze_repository(request)
    finally:
        gc.collect()


def _analyze_repository(request: AnalyzeRequest) -> dict:
    """Clone and analyze a repository, always removing its temporary checkout."""
    cached_path = _cached_demo_path(request.repo_url)
    if cached_path is not None:
        try:
            with cached_path.open("r", encoding="utf-8") as cache_file:
                cached_graph = json.load(cache_file)
            if isinstance(cached_graph, dict):
                return cached_graph
        except (OSError, json.JSONDecodeError):
            # Regenerate from the requested source if a cache file is damaged.
            pass

    temp_dir = tempfile.mkdtemp(prefix="codebase-time-machine-")
    repo_dir = str(Path(temp_dir) / "repository")
    try:
        repo_path = GitMiner.clone_repo(request.repo_url, repo_dir)
        git_data = GitMiner.analyze_history(repo_path)
        tracked_files = list(git_data.get("files", {}).keys())
        ast_data = ASTParser().parse_repository(repo_path, tracked_files)
        return GraphBuilder.build(git_data, ast_data, repo_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Repository analysis failed: {exc}") from exc
    finally:
        _remove_temp_directory(temp_dir)
