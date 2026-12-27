"""Find importers potentially affected by changed files."""

import re

import networkx as nx


def find_impacted_files(changes: list[dict], graph: dict) -> list[str]:
    """Follow reverse import edges in a ChronoGraph response."""
    imports = nx.DiGraph()
    for node in graph.get("nodes", []):
        if isinstance(node, dict) and isinstance(node.get("id"), str):
            imports.add_node(node["id"])
    for edge in graph.get("edges", []):
        if not isinstance(edge, dict):
            continue
        source, target = edge.get("source"), edge.get("target")
        kinds = edge.get("types", [edge.get("type")])
        if "import" in kinds and source in imports and target in imports:
            imports.add_edge(source, target)

    changed = {
        path for change in changes
        for path in (change["path"], change.get("previous_path")) if path
    }
    affected = set()
    for path in changed:
        if path in imports:
            affected.update(nx.ancestors(imports, path))
    return sorted(affected - changed)


def describe_impact(changes: list[dict], graph: dict, impacted: list[str]) -> tuple[int, str]:
    """Score downstream coverage and render the relevant import edges."""
    changed = {
        path for change in changes
        for path in (change["path"], change.get("previous_path")) if path
    }
    graph_paths = {
        node["id"] for node in graph.get("nodes", [])
        if isinstance(node, dict) and isinstance(node.get("id"), str)
    }
    score = round(100 * len(impacted) / len(graph_paths)) if graph_paths else 0
    paths = sorted(changed | set(impacted))
    identifiers = {path: f"n{index}" for index, path in enumerate(paths)}
    lines = ["flowchart LR"]
    for path, identifier in identifiers.items():
        label = re.sub(r'[^\w./ -]', "_", path)
        lines.append(f'    {identifier}["{label}"]')
    for edge in graph.get("edges", []):
        if not isinstance(edge, dict):
            continue
        source, target = edge.get("source"), edge.get("target")
        if ("import" in edge.get("types", [edge.get("type")])
                and source in identifiers and target in identifiers):
            lines.append(f"    {identifiers[source]} --> {identifiers[target]}")
    return score, "\n".join(lines)
