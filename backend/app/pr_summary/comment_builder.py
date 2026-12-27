"""Format a deterministic pull request summary."""

from .diff_mapper import map_changes
from .impact_graph import describe_impact, find_impacted_files
from .test_suggester import suggest_tests
from ..models.pr_schemas import ChangedFile


def build_summary(files: list[ChangedFile], graph: dict | None = None) -> dict:
    """Return structured findings and a Markdown comment preview."""
    graph = graph or {}
    changes = map_changes(files)
    impacted = find_impacted_files(changes, graph)
    impact_score, mermaid = describe_impact(changes, graph, impacted)
    available = [
        node["id"] for node in graph.get("nodes", [])
        if isinstance(node, dict) and isinstance(node.get("id"), str)
    ]
    paths = [change["path"] for change in changes]
    tests = suggest_tests(paths + impacted, available + paths)
    lines = [
        "## ChronoGraph change summary",
        "",
        f"{len(changes)} files changed, +{sum(f.additions for f in files)} / -{sum(f.deletions for f in files)}.",
        "",
        "### Changed files",
    ]
    lines.extend(f"- `{c['path']}` ({c['status']}, +{c['additions']} / -{c['deletions']})" for c in changes)
    lines.extend(["", "### Potentially affected files"])
    lines.extend(f"- `{path}`" for path in impacted)
    if not impacted:
        lines.append("No additional importers found in the supplied graph.")
    lines.extend(["", f"Impact score: {impact_score}/100", "", "### Dependency graph",
                  "```mermaid", mermaid, "```"])
    lines.extend(["", "### Suggested tests"])
    lines.extend(f"- `{path}`" for path in tests)
    if not tests:
        lines.append("No matching test paths found.")
    return {
        "changes": changes,
        "impacted_files": impacted,
        "impact_score": impact_score,
        "mermaid": mermaid,
        "suggested_tests": tests,
        "markdown": "\n".join(lines),
    }
