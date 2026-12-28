export interface GraphNode {
  id: string;
  loc: number;
  functions: string[];
  classes: string[];
  internal_imports: string[];
  commit_count: number;
  bug_fix_count: number;
  last_modified: string | null;
  authors: string[];
  hotspot_score: number;
  blast_radius: string[];
  code_snippet: string;
  recent_commits: string[];
}

export interface GraphEdge {
  source: string;
  target: string;
  type: "import" | "temporal";
  co_changes?: number;
}

export interface TimelineSnapshot {
  commit_hash: string;
  date: string;
  message: string;
  active_files: string[];
}

export interface SummaryStats {
  file_count: number;
  edge_count: number;
  import_edge_count: number;
  temporal_edge_count: number;
  average_hotspot_score: number;
  snapshot_count: number;
  health_score?: number;
  circular_dependencies?: string[][];
  bus_factor_files?: string[];
}

export interface RepoGraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  timeline_snapshots: TimelineSnapshot[];
  summary_stats: SummaryStats;
}

export interface AskRepoRequest {
  repo_url?: string | null;
  graph_data?: Pick<RepoGraphData, "nodes" | "edges"> | null;
  question: string;
  mode?: "graphrag" | "baseline";
}

export interface AskRepoResponse {
  answer: string;
  cited_nodes: string[];
  retrieved_nodes: string[];
  entry_nodes: string[];
  expanded_nodes: string[];
  prompt_tokens: number;
  latency_ms: number;
  mode: "llm" | "fallback";
  retrieval_mode: "graphrag" | "baseline";
}

export interface DemoRepo {
  name: string;
  repo_url: string;
  description: string;
}

export interface NodeExplanation {
  summary: string;
  architectural_role: string;
  hotspot_diagnosis: string;
  key_responsibilities: string[];
}

export interface AffectedFile {
  file: string;
  reason: string;
  suggested_fix: string;
}

export interface SimulationResult {
  risk_level: "HIGH" | "MEDIUM" | "LOW";
  impact_summary: string;
  affected_files: AffectedFile[];
  patches?: SimulationPatch[];
}

export interface SimulationPatch {
  file: string;
  original_snippet: string;
  patched_snippet: string;
}

export interface TourStep {
  step_number: number;
  node_id: string;
  badge: string;
  title: string;
  narration: string;
}

export interface TourResult {
  steps: TourStep[];
}
