"""Mine commit history for file activity and temporal relationships."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import Any

from git import Repo
from git.exc import GitCommandError


class GitMiner:
    """Collect file-level history metrics from a Git repository."""

    MAX_COMMITS = 100
    CLONE_TIMEOUT_SECONDS = 45
    CODE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".cpp", ".go", ".rs"}
    IGNORED_DIRECTORIES = {
        "node_modules",
        "venv",
        ".git",
        "dist",
        "build",
        "test",
        "tests",
        "spec",
        "__tests__",
    }
    BUG_TERMS = re.compile(r"fix|bug|patch|hotfix|error|revert", re.IGNORECASE)

    @classmethod
    def _is_code_file(cls, file_path: str) -> bool:
        """Return whether a repo-relative POSIX path is in scope."""
        path = PurePosixPath(file_path.replace("\\", "/"))
        if path.suffix.lower() not in cls.CODE_EXTENSIONS:
            return False
        if re.search(r"\.(?:test|spec)\.", path.name, re.IGNORECASE):
            return False
        return not any(part.lower() in cls.IGNORED_DIRECTORIES for part in path.parts[:-1])

    @classmethod
    def clone_repo(cls, repo_url: str, target_dir: str) -> str:
        """Shallow-clone one branch, aborting the Git process after 45 seconds."""
        target = Path(target_dir).expanduser().resolve()
        try:
            # GitPython does not support kill_after_timeout on Windows. Run its Git
            # clone command as a child process so the timeout is enforceable there too.
            process = subprocess.Popen(
                ["git", "clone", "--depth=100", "--single-branch", repo_url, str(target)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
            )
            try:
                output, _ = process.communicate(timeout=cls.CLONE_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired as exc:
                process.kill()
                output, _ = process.communicate()
                raise TimeoutError(
                    f"Git clone exceeded {cls.CLONE_TIMEOUT_SECONDS} seconds. {output.strip()}"
                ) from exc
            if process.returncode:
                raise RuntimeError(output.strip() or f"git clone exited with {process.returncode}")
            # Verify the destination is a usable repository before reporting success.
            Repo(target, search_parent_directories=False)
            return str(target)
        except Exception as exc:
            # Avoid returning success for a partially created checkout after a timeout.
            detail = str(exc).strip() or exc.__class__.__name__
            raise ValueError(
                f"Could not clone repository {repo_url!r} into {str(target)!r} "
                f"within {cls.CLONE_TIMEOUT_SECONDS} seconds: {detail}"
            ) from exc

    @staticmethod
    def _default_branch(repo: Repo) -> Any:
        """Resolve the remote's advertised default branch, with local fallbacks."""
        try:
            origin = repo.remotes.origin
            head_ref = origin.refs.HEAD.reference
            return head_ref
        except (AttributeError, IndexError, KeyError, ValueError):
            pass

        try:
            return repo.active_branch
        except TypeError:  # Detached HEAD.
            return repo.head.commit

    @classmethod
    def _commit_files(cls, commit: Any) -> set[str]:
        """Return in-scope paths changed by a commit, including both rename sides."""
        changed: set[str] = set()
        if commit.parents:
            try:
                diffs = commit.diff(commit.parents[0], create_patch=False)
            except GitCommandError:
                # A shallow clone's oldest available commit can name a parent whose
                # object is outside the boundary. Treat that commit's tree as its
                # available change set rather than aborting the complete scan.
                return cls._tree_code_files(commit)
            for diff in diffs:
                for path in (diff.a_path, diff.b_path):
                    if path and cls._is_code_file(path):
                        changed.add(path.replace("\\", "/"))
        else:
            # Root commits have no parent to diff against. Prefer stats when Git can
            # provide them, and fall back to the tree for shallow/root edge cases.
            try:
                changed.update(
                    path.replace("\\", "/")
                    for path in commit.stats.files
                    if cls._is_code_file(path)
                )
            except GitCommandError:
                return cls._tree_code_files(commit)
        return changed

    @classmethod
    def _tree_code_files(cls, commit: Any) -> set[str]:
        return {
            obj.path.replace("\\", "/")
            for obj in commit.tree.traverse()
            if obj.type == "blob" and cls._is_code_file(obj.path)
        }

    @classmethod
    def _active_files(cls, commit: Any) -> list[str]:
        return sorted(
            obj.path.replace("\\", "/")
            for obj in commit.tree.traverse()
            if obj.type == "blob" and cls._is_code_file(obj.path)
        )

    @classmethod
    def analyze_history(cls, repo_path: str) -> dict:
        """Analyze up to the latest 100 commits on the repository's default branch."""
        try:
            repo = Repo(repo_path, search_parent_directories=False)
            branch = cls._default_branch(repo)
            commits = list(repo.iter_commits(branch, max_count=cls.MAX_COMMITS))
        except Exception as exc:
            raise ValueError(f"Could not analyze Git history at {repo_path!r}: {exc}") from exc

        # Git returns newest first. Keep this order for the most-recent file metadata,
        # and use the reversed sequence for chronological snapshots.
        file_metrics: dict[str, dict[str, Any]] = {}
        co_changes: Counter[tuple[str, str]] = Counter()

        for commit in commits:
            changed_files = cls._commit_files(commit)
            message = commit.message or ""
            author = commit.author.name or "Unknown"
            timestamp = commit.committed_datetime.isoformat()

            for file_path in changed_files:
                metric = file_metrics.setdefault(
                    file_path,
                    {
                        "commit_count": 0,
                        "bug_fix_count": 0,
                        "last_modified": timestamp,
                        "authors": [],
                        "recent_commits": [],
                        "_authors": set(),
                        "_author_commit_counts": Counter(),
                    },
                )
                metric["commit_count"] += 1
                if cls.BUG_TERMS.search(message):
                    metric["bug_fix_count"] += 1
                metric["_authors"].add(author)
                metric["_author_commit_counts"][author] += 1
                if len(metric["recent_commits"]) < 5:
                    metric["recent_commits"].append((commit.summary or "").strip())

            # Count pairs once per commit. Large commits usually represent formatting
            # or generated changes and are excluded from the coupling signal.
            if len(changed_files) <= 15:
                co_changes.update(combinations(sorted(changed_files), 2))

        for metric in file_metrics.values():
            metric["authors"] = sorted(metric.pop("_authors"))
            metric["author_commit_counts"] = dict(sorted(metric.pop("_author_commit_counts").items()))

        chronological = list(reversed(commits))
        if len(chronological) <= 10:
            selected = chronological
        else:
            # Integer spacing yields ten distinct positions including both endpoints.
            selected = [
                chronological[index]
                for index in ((i * (len(chronological) - 1)) // 9 for i in range(10))
            ]

        timeline_snapshots = []
        for commit in selected:
            timeline_snapshots.append(
                {
                    "commit_hash": commit.hexsha[:7],
                    "date": commit.committed_datetime.isoformat(),
                    "message": (commit.summary or "").strip(),
                    "active_files": cls._active_files(commit),
                }
            )

        temporal_coupling = [
            {"source": source, "target": target, "co_changes": count}
            for (source, target), count in sorted(co_changes.items())
            if count >= 3
        ]

        return {
            "files": file_metrics,
            "temporal_coupling": temporal_coupling,
            "timeline_snapshots": timeline_snapshots,
        }


if __name__ == "__main__":
    sample_repo = Path(__file__).resolve().parents[1] / "cached_repos" / "sample"
    source = sys.argv[1] if len(sys.argv) > 1 else str(sample_repo)
    if source.startswith(("https://", "http://", "git@")):
        repo_path = GitMiner.clone_repo(source, str(sample_repo))
    elif Path(source).exists():
        repo_path = source
    else:
        raise SystemExit(
            f"Repository {source!r} does not exist. Pass a local Git repo path "
            "or a Git URL as the first argument."
        )

    summary = GitMiner.analyze_history(repo_path)
    print(f"Analyzed files: {len(summary['files'])}")
    print(f"Temporal coupling pairs: {len(summary['temporal_coupling'])}")
    print(f"Timeline snapshots: {len(summary['timeline_snapshots'])}")
