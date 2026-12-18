"""LLM-assisted code explanations with deterministic offline fallbacks."""

from __future__ import annotations

import json
import os
from pathlib import PurePosixPath
from typing import Any

try:
    from openai import OpenAI
except Exception:  # Keep the analyzer usable if the SDK is unavailable at runtime.
    OpenAI = None  # type: ignore[assignment,misc]


class AICopilot:
    """Explain files and estimate change impact without requiring an API key."""

    MODEL = "gpt-4o-mini"

    def __init__(self) -> None:
        self.client = None
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key and OpenAI is not None:
            try:
                self.client = OpenAI(api_key=api_key)
            except Exception:
                self.client = None

    @staticmethod
    def _list(value: Any) -> list:
        return value if isinstance(value, list) else []

    @staticmethod
    def _file_name(node: dict) -> str:
        return str(node.get("id") or node.get("file") or node.get("path") or "unknown file")

    def _ask_for_json(self, instruction: str, payload: dict) -> dict | None:
        if self.client is None:
            return None
        try:
            response = self.client.chat.completions.create(
                model=self.MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a codebase analysis assistant. Use only the supplied evidence. "
                            "Return one JSON object matching the requested schema."
                        ),
                    },
                    {
                        "role": "user",
                        "content": instruction + "\n\nEvidence:\n" + json.dumps(payload, ensure_ascii=False),
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            content = response.choices[0].message.content
            result = json.loads(content or "")
            return result if isinstance(result, dict) else None
        except Exception:
            # Timeouts, SDK errors, malformed output, and API failures all use fallback.
            return None

    @staticmethod
    def _string_list(value: Any, fallback: list[str]) -> list[str]:
        if not isinstance(value, list):
            return fallback
        return [str(item) for item in value if isinstance(item, (str, int, float))]

    @staticmethod
    def _number(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            return default

    def explain_node(self, node: dict, neighbors: list[dict]) -> dict:
        """Return a grounded explanation, falling back to structural evidence."""
        node = node if isinstance(node, dict) else {}
        neighbors = [item for item in neighbors if isinstance(item, dict)]
        path = self._file_name(node)
        functions = self._string_list(node.get("functions"), [])
        imports = self._string_list(node.get("internal_imports") or node.get("imports"), [])
        recent_commits = self._string_list(node.get("recent_commits"), [])
        blast_radius = self._string_list(node.get("blast_radius"), [])
        neighbor_names = [self._file_name(item) for item in neighbors]

        payload = {
            "node": {
                "id": path,
                "functions": functions,
                "classes": self._string_list(node.get("classes"), []),
                "imports": imports,
                "recent_commits": recent_commits,
                "commit_count": node.get("commit_count", 0),
                "bug_fix_count": node.get("bug_fix_count", 0),
                "hotspot_score": node.get("hotspot_score", 0),
                "blast_radius": blast_radius,
                "code_snippet": str(node.get("code_snippet", ""))[:7000],
            },
            "neighbors": neighbor_names,
        }
        generated = self._ask_for_json(
            "Explain this file. Return summary (string), architectural_role (string), "
            "hotspot_diagnosis (string), key_responsibilities (array of strings).",
            payload,
        )
        if generated is not None:
            return {
                "summary": str(generated.get("summary") or self._fallback_explanation(node, neighbors)["summary"]),
                "architectural_role": str(
                    generated.get("architectural_role")
                    or self._fallback_explanation(node, neighbors)["architectural_role"]
                ),
                "hotspot_diagnosis": str(
                    generated.get("hotspot_diagnosis")
                    or self._fallback_explanation(node, neighbors)["hotspot_diagnosis"]
                ),
                "key_responsibilities": self._string_list(
                    generated.get("key_responsibilities"),
                    self._fallback_explanation(node, neighbors)["key_responsibilities"],
                ),
            }
        return self._fallback_explanation(node, neighbors)

    def _fallback_explanation(self, node: dict, neighbors: list[dict]) -> dict:
        path = self._file_name(node)
        functions = self._string_list(node.get("functions"), [])
        classes = self._string_list(node.get("classes"), [])
        imports = self._string_list(node.get("internal_imports") or node.get("imports"), [])
        commits = self._string_list(node.get("recent_commits"), [])
        blast = self._string_list(node.get("blast_radius"), [])
        filename = PurePosixPath(path).name.lower()
        if any(token in filename for token in ("route", "api", "view", "controller")):
            role = "Request or application entry point"
        elif any(token in filename for token in ("model", "schema", "entity")):
            role = "Data model or schema"
        elif any(token in filename for token in ("config", "setting")):
            role = "Configuration"
        elif any(token in filename for token in ("util", "helper", "common")):
            role = "Shared utility module"
        elif classes:
            role = "Core implementation defining " + ", ".join(classes[:3])
        elif functions:
            role = "Functional implementation module"
        else:
            role = "Source module; its exact role is not evident from available symbols"

        responsibilities = [f"Defines {name}()." for name in functions[:5]]
        responsibilities.extend(f"Defines class {name}." for name in classes[:3])
        responsibilities.extend(f"Depends on {name}." for name in imports[:3])
        if not responsibilities:
            responsibilities.append("No function, class, or internal import metadata was available.")

        commit_count = int(self._number(node.get("commit_count")))
        bug_count = int(self._number(node.get("bug_fix_count")))
        hotspot = self._number(node.get("hotspot_score"))
        if hotspot >= 70 or bug_count >= 5:
            hotspot_diagnosis = (
                f"High change risk: hotspot score {hotspot:g}/100 with {bug_count} bug-fix commits. "
                "Changes here deserve focused review and regression coverage."
            )
        elif hotspot >= 35 or bug_count >= 2:
            hotspot_diagnosis = (
                f"Moderate change risk: hotspot score {hotspot:g}/100 and {bug_count} bug-fix commits "
                f"across {commit_count} observed changes."
            )
        else:
            hotspot_diagnosis = (
                f"Low observed hotspot activity: score {hotspot:g}/100, {bug_count} bug-fix commits, "
                f"and {commit_count} total changes in the analyzed history."
            )
        summary = (
            f"{path} is a {role.lower()}. It defines {len(functions)} functions and "
            f"{len(classes)} classes, imports {len(imports)} tracked modules, and has "
            f"{len(blast)} downstream files in its blast radius."
        )
        if commits:
            summary += " Recent history includes: " + "; ".join(commits[:2]) + "."
        if neighbors:
            summary += f" It is connected to {len(neighbors)} supplied neighboring files."
        return {
            "summary": summary,
            "architectural_role": role,
            "hotspot_diagnosis": hotspot_diagnosis,
            "key_responsibilities": responsibilities,
        }

    def simulate_change(self, target_node: dict, proposed_change: str, downstream_nodes: list[dict]) -> dict:
        """Estimate affected files and risk, using structural fallback when needed."""
        target_node = target_node if isinstance(target_node, dict) else {}
        downstream_nodes = [item for item in downstream_nodes if isinstance(item, dict)]
        target_file = self._file_name(target_node)
        functions = self._string_list(target_node.get("functions"), [])
        hotspot = self._number(target_node.get("hotspot_score"))
        blast_count = max(len(downstream_nodes), len(self._list(target_node.get("blast_radius"))))
        risk = "HIGH" if blast_count >= 10 or hotspot >= 75 else (
            "MEDIUM" if blast_count >= 3 or hotspot >= 40 else "LOW"
        )
        affected = []
        for downstream in downstream_nodes:
            downstream_file = self._file_name(downstream)
            downstream_functions = self._string_list(downstream.get("functions"), [])
            if downstream_functions:
                reason = (
                    f"This connected file defines {', '.join(downstream_functions[:4])}, "
                    f"which may rely on behavior from {target_file}."
                )
            else:
                reason = f"This connected file may depend on behavior from {target_file}."
            affected.append(
                {
                    "file": downstream_file,
                    "reason": reason,
                    "suggested_fix": (
                        "Review this file's calls and add or update a focused regression test "
                        "for the changed behavior."
                    ),
                }
            )
        top_downstream = sorted(
            downstream_nodes,
            key=lambda item: (
                self._number(item.get("hotspot_score")),
                self._number(item.get("commit_count")),
                self._file_name(item),
            ),
            reverse=True,
        )[:1]
        patch_nodes = [target_node, *top_downstream]
        fallback_patches = [
            self._fallback_patch(item, proposed_change)
            for item in patch_nodes
        ]
        fallback = {
            "risk_level": risk,
            "impact_summary": (
                f"Changing {target_file} ({len(functions)} known functions) may affect "
                f"{len(affected)} supplied downstream files. {blast_count} files are indicated "
                f"by the available blast-radius data. Proposed change: {proposed_change.strip() or 'unspecified'}."
            ),
            "affected_files": affected,
        }
        payload = {
            "target_node": {
                "id": target_file,
                "functions": functions,
                "code_snippet": str(target_node.get("code_snippet", ""))[:9000],
                "hotspot_score": hotspot,
                "blast_radius": self._list(target_node.get("blast_radius")),
            },
            "proposed_change": proposed_change,
            "downstream_nodes": [
                {
                    "id": self._file_name(item),
                    "functions": self._string_list(item.get("functions"), []),
                    "code_snippet": str(item.get("code_snippet", ""))[:5000],
                }
                for item in downstream_nodes
            ],
            "patch_targets": [patch["file"] for patch in fallback_patches],
        }
        generated = self._ask_for_json(
            "Simulate this code change. Return risk_level (HIGH, MEDIUM, or LOW), "
            "impact_summary (string), affected_files (array of objects with file, reason, suggested_fix), "
            "and patches (array of objects with file, original_snippet, patched_snippet) for each patch_target. "
            "Use only supplied source snippets. Make a minimal, concrete diff for the proposed change; "
            "if the source does not support a safe code edit, return its original snippet unchanged.",
            payload,
        )
        if generated is None:
            return {**fallback, "patches": fallback_patches}

        generated_risk = str(generated.get("risk_level", "")).upper()
        if generated_risk not in {"HIGH", "MEDIUM", "LOW"}:
            generated_risk = risk
        generated_files = generated.get("affected_files")
        if not isinstance(generated_files, list):
            generated_files = fallback["affected_files"]
        normalized_files = []
        for item in generated_files:
            if isinstance(item, dict):
                normalized_files.append(
                    {
                        "file": str(item.get("file") or "unknown file"),
                        "reason": str(item.get("reason") or "May depend on the changed behavior."),
                        "suggested_fix": str(
                            item.get("suggested_fix") or "Review usage and add a regression test."
                        ),
                    }
                )
        generated_patches = generated.get("patches")
        patches_by_file = {}
        allowed_files = {patch["file"] for patch in fallback_patches}
        if isinstance(generated_patches, list):
            for item in generated_patches:
                if not isinstance(item, dict):
                    continue
                file_name = str(item.get("file") or "")
                if file_name in allowed_files and isinstance(item.get("original_snippet"), str) and isinstance(item.get("patched_snippet"), str):
                    patches_by_file[file_name] = {
                        "file": file_name,
                        "original_snippet": item["original_snippet"],
                        "patched_snippet": item["patched_snippet"],
                    }
        patches = [patches_by_file.get(item["file"], item) for item in fallback_patches]
        return {
            "risk_level": generated_risk,
            "impact_summary": str(generated.get("impact_summary") or fallback["impact_summary"]),
            "affected_files": normalized_files,
            "patches": patches,
        }

    def _fallback_patch(self, node: dict, proposed_change: str) -> dict:
        """Return a stable, source-preserving patch preview when no model is available."""
        file_name = self._file_name(node)
        original = str(node.get("code_snippet", "") or "")[:6000]
        suffix = PurePosixPath(file_name).suffix.lower()
        comment = "#" if suffix == ".py" else "//"
        note = f"{comment} Proposed change: {proposed_change.strip() or 'unspecified'}"
        patched = f"{original.rstrip()}\n{note}\n" if original.strip() else f"{note}\n"
        return {"file": file_name, "original_snippet": original, "patched_snippet": patched}

    def generate_tour(self, graph_data: dict) -> dict:
        """Create a five-step, evidence-based onboarding route through a graph."""
        import networkx as nx

        graph_data = graph_data if isinstance(graph_data, dict) else {}
        nodes = [item for item in graph_data.get("nodes", []) if isinstance(item, dict)]
        edges = [item for item in graph_data.get("edges", []) if isinstance(item, dict)]
        if not nodes:
            return {"steps": []}
        by_id = {self._file_name(item): item for item in nodes}
        graph = nx.DiGraph()
        graph.add_nodes_from(by_id)
        temporal_edges = []
        for edge in edges:
            source, target = str(edge.get("source", "")), str(edge.get("target", ""))
            edge_types = edge.get("types") or [edge.get("type")]
            if "import" in edge_types and source in by_id and target in by_id:
                graph.add_edge(source, target)
            if "temporal" in edge_types and source in by_id and target in by_id:
                temporal_edges.append(edge)
        centrality = nx.betweenness_centrality(graph) if len(graph) > 1 else {key: 0.0 for key in graph}
        rank = lambda item: (
            graph.out_degree(self._file_name(item)),
            centrality.get(self._file_name(item), 0.0),
            self._number(item.get("commit_count")),
        )
        core = max(nodes, key=rank)
        hotspot = max(nodes, key=lambda item: (self._number(item.get("hotspot_score")), self._file_name(item)))
        bottleneck = max(
            nodes,
            key=lambda item: (
                len(self._list(item.get("blast_radius"))) or len(nx.descendants(graph, self._file_name(item))),
                self._number(item.get("hotspot_score")),
            ),
        )

        summary = graph_data.get("summary_stats", {})
        bus_files = summary.get("bus_factor_files", []) if isinstance(summary, dict) else []
        if bus_files:
            risk_node = by_id.get(str(bus_files[0]), max(nodes, key=lambda item: self._number(item.get("commit_count"))))
            risk_badge, risk_title = "BUS FACTOR", "Knowledge concentration risk"
            risk_narration = f"{self._file_name(risk_node)} is flagged as a bus-factor risk: one contributor accounts for at least 85% of its commits."
        else:
            cycles = summary.get("circular_dependencies", []) if isinstance(summary, dict) else []
            if cycles:
                cycle = cycles[0]
                risk_node = by_id.get(str(cycle[0]), nodes[0]) if isinstance(cycle, list) and cycle else nodes[0]
                risk_badge, risk_title = "CIRCULAR DEPENDENCY", "Trace the import cycle"
                risk_narration = f"This file participates in a detected import cycle: {' → '.join(cycle)} → {cycle[0]}." if isinstance(cycle, list) and cycle else "This file is part of a detected circular dependency."
            elif temporal_edges:
                edge = max(temporal_edges, key=lambda item: self._number(item.get("co_changes", item.get("temporal_co_changes"))))
                risk_node = by_id.get(str(edge.get("source")), nodes[0])
                risk_badge, risk_title = "TEMPORAL COUPLING", "Review coupled change history"
                risk_narration = f"This file has the strongest observed temporal coupling, with {edge.get('co_changes', edge.get('temporal_co_changes', 0))} co-changes alongside {edge.get('target', 'a connected file')}."
            else:
                risk_node = max(nodes, key=lambda item: self._number(item.get("bug_fix_count")))
                risk_badge, risk_title = "CHANGE RISK", "Review a recurring maintenance concern"
                risk_narration = f"No bus-factor, circular, or temporal risk was supplied, so this step highlights {self._file_name(risk_node)} for its observed maintenance activity."

        utility_candidates = [
            item for item in nodes
            if any(token in PurePosixPath(self._file_name(item)).name.lower() for token in ("util", "helper", "common", "extension", "plugin"))
        ]
        utility = max(utility_candidates or nodes, key=lambda item: (len(self._list(item.get("functions"))) + len(self._list(item.get("classes"))), self._file_name(item)))
        steps_source = [
            (core, "ENTRY / HUB", "Start at the architectural hub", f"{self._file_name(core)} has the strongest import out-degree, making it a useful starting point for tracing how this repository is assembled."),
            (hotspot, "BUG HOTSPOT", "Inspect the highest bug hotspot", f"{self._file_name(hotspot)} has the highest hotspot score ({self._number(hotspot.get('hotspot_score')):g}/100) in this graph."),
            (bottleneck, "BLAST RADIUS", "Follow the widest blast radius", f"{self._file_name(bottleneck)} reaches {len(self._list(bottleneck.get('blast_radius'))) or len(nx.descendants(graph, self._file_name(bottleneck)))} downstream files, so changes here deserve broad impact review."),
            (risk_node, risk_badge, risk_title, risk_narration),
            (utility, "UTILITY / EXTENSION", "Find a reusable extension point", f"Explore {self._file_name(utility)} for shared helpers, extension hooks, and reusable behavior."),
        ]
        steps = [
            {"step_number": index, "node_id": self._file_name(node), "badge": badge, "title": title, "narration": narration}
            for index, (node, badge, title, narration) in enumerate(steps_source, start=1)
        ]
        return {"steps": steps}
