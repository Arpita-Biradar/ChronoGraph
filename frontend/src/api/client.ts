import type {
  AskRepoRequest,
  AskRepoResponse,
  DemoRepo,
  GraphNode,
  NodeExplanation,
  RepoGraphData,
  SimulationResult,
  TourResult,
} from "../types/graph";

export const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body: unknown = await response.json();
      if (typeof body === "object" && body !== null && "detail" in body) {
        detail = String((body as { detail: unknown }).detail);
      }
    } catch {
      // Keep the status text when the server response is not JSON.
    }
    throw new Error(`API request failed: ${detail}`);
  }

  return (await response.json()) as T;
}

export function fetchDemos(): Promise<DemoRepo[]> {
  return requestJson<DemoRepo[]>("/api/demos");
}

export function analyzeRepo(repoUrl: string): Promise<RepoGraphData> {
  return requestJson<RepoGraphData>("/api/analyze", {
    method: "POST",
    body: JSON.stringify({ repo_url: repoUrl }),
  });
}

export function askRepo(payload: AskRepoRequest, signal?: AbortSignal): Promise<AskRepoResponse> {
  return requestJson<AskRepoResponse>("/api/ask-repo", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export function explainNode(
  node: GraphNode,
  neighbors: GraphNode[],
): Promise<NodeExplanation> {
  return requestJson<NodeExplanation>("/api/explain-node", {
    method: "POST",
    body: JSON.stringify({ node, neighbors }),
  });
}

export function simulateChange(
  targetNode: GraphNode,
  proposedChange: string,
  downstreamNodes: GraphNode[],
): Promise<SimulationResult> {
  return requestJson<SimulationResult>("/api/simulate-change", {
    method: "POST",
    body: JSON.stringify({
      target_node: targetNode,
      proposed_change: proposedChange,
      downstream_nodes: downstreamNodes,
    }),
  });
}

export function generateTour(graphData: RepoGraphData): Promise<TourResult> {
  return requestJson<TourResult>("/api/generate-tour", {
    method: "POST",
    body: JSON.stringify({ graph_data: graphData }),
  });
}
