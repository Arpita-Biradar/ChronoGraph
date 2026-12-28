import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  useEdgesState,
  useNodesState,
  MarkerType,
  type Edge,
  type Node,
  type OnEdgesChange,
  type OnNodesChange,
} from "@xyflow/react";
import { AlertCircle, Boxes, Download, FileCode2, GitCommitHorizontal, LoaderCircle, Maximize2, Minimize2, MessageSquareText, MousePointer2, Scan, Send, X } from "lucide-react";
import { analyzeRepo, askRepo, fetchDemos } from "./api/client";
import FileNode, { type FileNodeData } from "./components/FileNode";
import HotspotSidebar from "./components/HotspotSidebar";
import InspectorDrawer from "./components/InspectorDrawer";
import TimeMachineBar from "./components/TimeMachineBar";
import TopBar from "./components/TopBar";
import GuidedTourOverlay from "./components/GuidedTourOverlay";
import RepoViews, { ViewSwitcher, type RepoView } from "./components/RepoViews";
import { getLayoutedElements } from "./utils/elkLayout";
import type { AskRepoResponse, DemoRepo, GraphEdge, GraphNode, RepoGraphData, TimelineSnapshot, TourStep } from "./types/graph";
import "@xyflow/react/dist/style.css";
import "./App.css";

const nodeTypes = { file: FileNode };

function Workspace() {
  const [demos, setDemos] = useState<DemoRepo[]>([]);
  const [repoUrl, setRepoUrl] = useState("");
  const [loadedRepoUrl, setLoadedRepoUrl] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [graph, setGraph] = useState<RepoGraphData | null>(null);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node<FileNodeData>>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [snapshots, setSnapshots] = useState<TimelineSnapshot[]>([]);
  const [timelineIndex, setTimelineIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [focusMode, setFocusMode] = useState<"search" | "selection" | "citations" | null>(null);
  const [askOpen, setAskOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [askResult, setAskResult] = useState<AskRepoResponse | null>(null);
  const [askError, setAskError] = useState("");
  const [asking, setAsking] = useState(false);
  const [focusedCitations, setFocusedCitations] = useState<string[]>([]);
  const askController = useRef<AbortController | null>(null);
  const [layoutVersion, setLayoutVersion] = useState(0);
  const [showTemporal, setShowTemporal] = useState(false);
  const [view, setView] = useState<RepoView>("graph");
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [fullscreenFallback, setFullscreenFallback] = useState(false);
  const canvasRef = useRef<HTMLDivElement>(null);
  const [healthReportOpen, setHealthReportOpen] = useState(false);
  const [guidedTourOpen, setGuidedTourOpen] = useState(false);
  const [guidedTourStep, setGuidedTourStep] = useState<TourStep | null>(null);
  const initialLoadStarted = useRef(false);
  const flow = useReactFlow();

  useEffect(() => {
    const syncFullscreen = () => {
      const active = document.fullscreenElement === canvasRef.current;
      setIsFullscreen(active);
      if (active) setFullscreenFallback(false);
    };
    document.addEventListener("fullscreenchange", syncFullscreen);
    return () => document.removeEventListener("fullscreenchange", syncFullscreen);
  }, []);

  useEffect(() => {
    if (!fullscreenFallback) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setFullscreenFallback(false);
        setIsFullscreen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [fullscreenFallback]);

  useEffect(() => {
    if (view !== "graph") return;
    const timer = window.setTimeout(() => {
      void flow.fitView({ padding: 0.24, maxZoom: 1.1, duration: 550 });
    }, 150);
    return () => window.clearTimeout(timer);
  }, [isFullscreen, view, flow]);

  async function toggleFullscreen() {
    const container = canvasRef.current;
    if (!container) return;
    if (document.fullscreenElement === container) {
      await document.exitFullscreen();
      return;
    }
    if (fullscreenFallback) {
      setFullscreenFallback(false);
      setIsFullscreen(false);
      return;
    }
    if (container.requestFullscreen && document.fullscreenEnabled) {
      try {
        await container.requestFullscreen();
        return;
      } catch {
        // Browsers can deny native fullscreen in embedded contexts.
      }
    }
    setFullscreenFallback(true);
    setIsFullscreen(true);
  }

  useEffect(() => () => { askController.current?.abort(); }, []);

  useEffect(() => {
    let mounted = true;
    fetchDemos().then((items) => {
      if (mounted) setDemos(items);
    }).catch(() => {
      if (mounted) setDemos([]);
    });
    return () => { mounted = false; };
  }, []);

  const loadRepository = useCallback(async (requestedUrl?: string) => {
    const url = (requestedUrl ?? repoUrl).trim();
    if (!url) return;
    setRepoUrl(url);
    setLoading(true);
    setGuidedTourOpen(false);
    setGuidedTourStep(null);
    setError("");
    setPlaying(false);
    setFocusMode(null);
    setView("graph");
    setAskOpen(false);
    askController.current?.abort();
    askController.current = null;
    setAsking(false);
    setAskResult(null);
    setAskError("");
    setQuestion("");
    setFocusedCitations([]);
    try {
      const result = await analyzeRepo(url);
      const flowNodes: Node<FileNodeData>[] = result.nodes.map((node: GraphNode) => ({
        id: node.id,
        type: "file",
        position: { x: 0, y: 0 },
        width: 244,
        height: 126,
        data: { ...node, focusState: "normal" },
      }));
      const flowEdges: Edge[] = result.edges.map((edge: GraphEdge, index) => {
        const temporal = edge.type === "temporal";
        const color = temporal ? "#a78bfa" : "#38bdf8";
        return {
          id: `edge-${index}-${edge.source}-${edge.target}`,
          source: edge.source,
          target: edge.target,
          type: "default",
          animated: temporal,
          markerEnd: temporal ? undefined : { type: MarkerType.ArrowClosed, color },
          style: { stroke: color, strokeWidth: temporal ? 1.5 : 1.8, strokeDasharray: temporal ? "5 5" : undefined },
          label: temporal && edge.co_changes ? `${edge.co_changes}×` : undefined,
          labelStyle: { fill: "#cbd5e1", fontSize: 10 },
        };
      });
      const layout = await getLayoutedElements(flowNodes, flowEdges, "RIGHT");
      setGraph(result);
      setLoadedRepoUrl(url);
      setNodes(layout.nodes);
      setEdges(layout.edges);
      setLayoutVersion((version) => version + 1);
      setSnapshots(result.timeline_snapshots);
      setTimelineIndex(0);
      setSelectedId(null);
      setFocusMode(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Repository analysis failed.");
    } finally {
      setLoading(false);
    }
  }, [repoUrl]);

  async function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!graph || !text || asking || loading) return;
    const controller = new AbortController();
    askController.current = controller;
    setAsking(true);
    setAskError("");
    setAskResult(null);
    try {
      const canonical = (url: string) => url.trim().toLowerCase().replace(/\/$/, "").replace(/\.git$/, "");
      const demo = demos.find((item) => canonical(item.repo_url) === canonical(loadedRepoUrl));
      const payload = demo
        ? { question: text, repo_url: demo.repo_url }
        : { question: text, graph_data: { nodes: graph.nodes, edges: graph.edges } };
      const result = await askRepo(payload, controller.signal);
      if (controller.signal.aborted) return;
      setAskResult(result);
      const available = new Set(graph.nodes.map((node) => node.id));
      const cited = [...new Set(result.cited_nodes)].filter((id) => available.has(id));
      if (cited.length) {
        setPlaying(false);
        setGuidedTourOpen(false);
        setGuidedTourStep(null);
        setSelectedId(null);
        setFocusedCitations(cited);
        setFocusMode("citations");
      }
    } catch (error) {
      if (!controller.signal.aborted) setAskError(error instanceof Error ? error.message : "Could not answer the question.");
    } finally {
      if (askController.current === controller) {
        askController.current = null;
        setAsking(false);
      }
    }
  }

  useEffect(() => {
    if (initialLoadStarted.current) return;
    initialLoadStarted.current = true;
    void loadRepository("https://github.com/sindresorhus/ky");
  }, [loadRepository]);

  const normalizedSearch = search.trim().toLowerCase();
  const matchingIds = useMemo(() => {
    if (!normalizedSearch) return new Set<string>();
    const terms = normalizedSearch.split(/\s+/).filter(Boolean);
    return new Set(nodes.filter((node) => {
      const searchable = [node.id, ...node.data.functions, ...node.data.classes].join(" ").toLowerCase();
      return searchable.includes(normalizedSearch) || terms.every((term) => searchable.includes(term));
    }).map((node) => node.id));
  }, [nodes, normalizedSearch]);

  const selectedNode = nodes.find((node) => node.id === selectedId);
  const blastRadius = new Set(selectedNode?.data.blast_radius ?? []);
  const tourNode = guidedTourStep ? nodes.find((node) => node.id === guidedTourStep.node_id) : undefined;
  const tourBlastRadius = new Set(tourNode?.data.blast_radius ?? []);
  const handleTourStepChange = useCallback((step: TourStep | null) => setGuidedTourStep(step), []);

  const architectureReport = useMemo(() => {
    if (!graph) return "";
    const stats = graph.summary_stats;
    const cycles = stats.circular_dependencies ?? [];
    const busFiles = stats.bus_factor_files ?? [];
    const lines = [
      `# Architecture & Hotspot Report`, "", `Repository: ${repoUrl || "Loaded repository"}`, "",
      "## Repository overview", "",
      `- Files: ${stats.file_count}`, `- Import edges: ${stats.import_edge_count}`, `- Temporal edges: ${stats.temporal_edge_count}`,
      `- Snapshots: ${stats.snapshot_count}`, `- Average hotspot score: ${stats.average_hotspot_score.toFixed(2)}`, `- Health score: ${stats.health_score ?? "Unavailable"}/100`, "",
      "## Architecture hotspots", "",
      ...[...graph.nodes].sort((a, b) => b.hotspot_score - a.hotspot_score).slice(0, 10).map((node) => `- **${node.id}** — hotspot ${node.hotspot_score.toFixed(2)}, ${node.commit_count} commits, ${node.bug_fix_count} bug fixes`), "",
      "## Circular dependencies", "",
      ...(cycles.length ? cycles.map((cycle) => `- ${cycle.join(" → ")}${cycle.length ? ` → ${cycle[0]}` : ""}`) : ["- None detected."]), "",
      "## Bus-factor warnings", "",
      ...(busFiles.length ? busFiles.map((file) => `- **${file}** — single-author concentration risk`) : ["- None detected."]), "",
    ];
    return lines.join("\n");
  }, [graph, repoUrl]);

  function downloadArchitectureReport() {
    const blob = new Blob([architectureReport], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "ARCHITECTURE.md";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  const timelineVisibleIds = useMemo(() => {
    if (!snapshots.length) return null;
    return new Set(snapshots[Math.min(timelineIndex, snapshots.length - 1)]?.active_files ?? []);
  }, [snapshots, timelineIndex]);

  const visibleNodes = useMemo(() => nodes
    .filter((node) => guidedTourStep || focusMode === "citations" || timelineVisibleIds === null || timelineVisibleIds.has(node.id))
    .map((node) => {
      const isSelected = node.id === selectedId;
      const isInBlast = blastRadius.has(node.id);
      let focusState: FileNodeData["focusState"] = "normal";
      if (guidedTourStep) {
        if (node.id === guidedTourStep.node_id) focusState = "selected";
        else if (tourBlastRadius.has(node.id)) focusState = "blast";
        else focusState = "dim";
      } else if (isSelected) focusState = "selected";
      else if (focusMode === "citations") focusState = focusedCitations.includes(node.id) ? "match" : "dim";
      else if (selectedId && isInBlast) focusState = "blast";
      else if (focusMode === "search" && matchingIds.has(node.id)) focusState = "match";
      else if (focusMode === "selection" && selectedId) focusState = "dim";
      else if (focusMode === "search" && normalizedSearch) focusState = "dim";
      return { ...node, data: { ...node.data, focusState } };
    }), [nodes, timelineVisibleIds, selectedId, blastRadius, focusMode, matchingIds, normalizedSearch, guidedTourStep, tourBlastRadius, focusedCitations]);

  const visibleIds = useMemo(() => new Set(visibleNodes.map((node) => node.id)), [visibleNodes]);
  const visibleEdges = useMemo(
    () => edges.filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target) && (showTemporal || !edge.animated)),
    [edges, visibleIds, showTemporal],
  );

  const centerOnNode = useCallback((nodeId: string) => {
    const node = nodes.find((item) => item.id === nodeId);
    if (!node) return;
    flow.setCenter(
      node.position.x + (node.width ?? 244) / 2,
      node.position.y + (node.height ?? 126) / 2,
      { zoom: 1.15, duration: 500 },
    );
  }, [flow, nodes]);

  useEffect(() => {
    if (focusMode !== "search" || !normalizedSearch || matchingIds.size === 0) return;
    const firstMatch = nodes.find((node) => matchingIds.has(node.id));
    if (firstMatch) centerOnNode(firstMatch.id);
  }, [focusMode, matchingIds, nodes, normalizedSearch, centerOnNode]);

  useEffect(() => {
    if (!guidedTourStep?.node_id) return;
    const activeNode = nodes.find((node) => node.id === guidedTourStep.node_id);
    if (activeNode) void flow.fitView({ nodes: [{ id: guidedTourStep.node_id }], duration: 800, padding: 0.45 });
  }, [guidedTourStep, nodes, flow]);

  useEffect(() => {
    if (focusMode !== "citations" || !focusedCitations.length) return;
    const frame = requestAnimationFrame(() => {
      void flow.fitView({ nodes: focusedCitations.map((id) => ({ id })), duration: 800, padding: 0.35 });
    });
    return () => cancelAnimationFrame(frame);
  }, [focusMode, focusedCitations, flow]);

  return (
    <div className="app-shell">
      <TopBar
        demos={demos}
        repoUrl={repoUrl}
        loading={loading}
        search={search}
        onRepoUrlChange={setRepoUrl}
        onAnalyze={loadRepository}
        onGuidedTour={() => { if (graph) { setSelectedId(null); setFocusMode(null); setGuidedTourStep(null); setGuidedTourOpen(true); } }}
        guidedTourDisabled={!graph || loading}
        onSearchChange={(value) => {
          setSearch(value);
          setFocusMode(value.trim() ? "search" : null);
        }}
      />

      <main className="workspace">
        <HotspotSidebar nodes={nodes.map((node) => node.data)} selectedId={selectedId} onSelect={(id) => {
            setSelectedId(id || null);
            setFocusMode(id ? "selection" : null);
          centerOnNode(id);
        }} />

        <div ref={canvasRef} className={`canvas-wrap${fullscreenFallback ? " canvas-wrap--fullscreen-fallback" : ""}`}>
          {graph && (
            <div className="canvas-top-strip">
              <div className="canvas-meta">
                <span><Boxes size={14} /> {graph.summary_stats.file_count} FILES</span>
                <i />
                <span><GitCommitHorizontal size={14} /> {graph.summary_stats.snapshot_count} SNAPSHOTS</span>
                <button className="health-pill" type="button" onClick={() => setHealthReportOpen(true)}>Health: {graph.summary_stats.health_score ?? "—"}/100</button>
                <span className="canvas-meta__repo" title={repoUrl}>{repoUrl.replace(/^https?:\/\//, "")}</span>
              </div>
              <ViewSwitcher view={view} onChange={setView} />
              <button className="ask-repo__toggle" type="button" aria-expanded={askOpen} aria-controls="ask-repo-panel" onClick={() => setAskOpen(!askOpen)}>
                <MessageSquareText size={15} /> Ask Repo
              </button>
            </div>
          )}
          <div className="canvas-stage">

          {graph && (
            <div className="ask-repo">
              {askOpen && (
                <section id="ask-repo-panel" className="ask-repo__panel flex max-h-[calc(100%-24px)] flex-col overflow-hidden" aria-label="Ask Repo" onKeyDown={(event) => { if (event.key === "Escape") setAskOpen(false); }}>
                  <header className="ask-repo__header shrink-0">
                    <div><span>REPOSITORY Q&A</span><h2>Ask Repo</h2></div>
                    <button type="button" aria-label="Close Ask Repo" onClick={() => setAskOpen(false)}><X size={16} /></button>
                  </header>
                  <div className="ask-repo__body min-h-0 flex-1 overflow-y-auto pb-4">
                  <form className="ask-repo__form" onSubmit={submitQuestion}>
                    <label htmlFor="ask-repo-question">Question about this repository</label>
                    <textarea id="ask-repo-question" autoFocus rows={3} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Where is retry timing calculated?" />
                    <button type="submit" disabled={!question.trim() || asking || loading}>
                      {asking ? <LoaderCircle className="spin" size={14} /> : <Send size={14} />} {asking ? "Searching…" : "Ask question"}
                    </button>
                  </form>
                  <div className="ask-repo__response" aria-live="polite">
                    {askError && <p className="ask-repo__error" role="alert">{askError}</p>}
                    {askResult && <>
                      <h3>Answer</h3>
                      <p className="ask-repo__answer">{askResult.answer}</p>
                      {askResult.cited_nodes.length > 0 && <>
                        <h3>Referenced files</h3>
                        <div className="ask-repo__chips">
                          {[...new Set(askResult.cited_nodes)].map((id) => (
                            <button key={id} type="button" disabled={!graph.nodes.some((node) => node.id === id)} title={id} onClick={() => {
                              setPlaying(false);
                              setGuidedTourOpen(false);
                              setGuidedTourStep(null);
                              setSelectedId(null);
                              setFocusedCitations([id]);
                              setFocusMode("citations");
                            }}><FileCode2 size={13} />{id}</button>
                          ))}
                        </div>
                      </>}
                    </>}
                  </div>
                  </div>
                </section>
              )}
            </div>
          )}

          <div className={`graph-layer${view !== "graph" ? " graph-layer--hidden" : ""}`} inert={view !== "graph"} aria-hidden={view !== "graph"}>
          <Canvas
            nodes={visibleNodes}
            edges={visibleEdges}
            layoutVersion={layoutVersion}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            showTemporal={showTemporal}
            onShowTemporalChange={setShowTemporal}
            onNodeSelected={(id) => {
              setSelectedId(id || null);
              setFocusMode(id ? "selection" : null);
            }}
          />
          </div>
          {graph && view !== "graph" && <RepoViews
            view={view}
            nodes={graph.nodes.filter((node) => visibleIds.has(node.id))}
            edges={graph.edges}
            selectedId={selectedId}
            onSelect={(id) => { setSelectedId(id); setFocusMode("selection"); }}
          />}

          {loading && (
            <div className="canvas-overlay">
              <div className="loading-card"><LoaderCircle className="spin" size={23} /><strong>Mining repository history</strong><span>Mapping imports, commits, and hotspots…</span></div>
            </div>
          )}
          {!loading && error && (
            <div className="canvas-overlay"><div className="error-card"><AlertCircle size={19} /><span>{error}</span></div></div>
          )}
          {!loading && !graph && !error && (
            <div className="canvas-welcome">
              <div className="welcome-orbit"><div><Boxes size={30} /></div><i /><b /></div>
              <span className="eyebrow">TIME-AWARE CODE INTELLIGENCE</span>
              <h1>See how your codebase<br /><em>became itself.</em></h1>
              <p>Analyze a GitHub repository to map its architecture, find hotspots, and travel through its history.</p>
              <div className="welcome-hint"><MousePointer2 size={14} /> Start with a demo above or paste a repository URL</div>
            </div>
          )}
          {graph && visibleNodes.length === 0 && !loading && (
            <div className="canvas-empty-snapshot">No tracked files existed at this snapshot.</div>
          )}
          {graph && healthReportOpen && <div className="health-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setHealthReportOpen(false); }}><section className="health-modal" role="dialog" aria-modal="true" aria-labelledby="health-modal-title"><header><div><span>REPOSITORY HEALTH</span><h2 id="health-modal-title">Architecture report</h2></div><button type="button" aria-label="Close report" onClick={() => setHealthReportOpen(false)}><X size={17} /></button></header><div className="health-modal__score"><strong>{graph.summary_stats.health_score ?? "—"}<small>/100</small></strong><span>Repository health score</span></div><section><h3>Circular dependencies <small>{graph.summary_stats.circular_dependencies?.length ?? 0}</small></h3>{graph.summary_stats.circular_dependencies?.length ? <ul>{graph.summary_stats.circular_dependencies.map((cycle, index) => <li key={`${index}-${cycle.join("-")}`}>{cycle.join(" → ")} → {cycle[0]}</li>)}</ul> : <p>No circular dependencies detected.</p>}</section><section><h3>Bus-factor warnings <small>{graph.summary_stats.bus_factor_files?.length ?? 0}</small></h3>{graph.summary_stats.bus_factor_files?.length ? <ul>{graph.summary_stats.bus_factor_files.map((file) => <li key={file}><strong>{file}</strong><span>Single-author contribution concentration</span></li>)}</ul> : <p>No single-author warnings detected.</p>}</section><button className="health-modal__download" type="button" onClick={downloadArchitectureReport}><Download size={15} />Download ARCHITECTURE.md</button></section></div>}
          {graph && view === "graph" && selectedId && <button className="canvas-fit-toggle" type="button" title="Fit graph to view" aria-label="Fit graph to view" onClick={() => void flow.fitView({ padding: 0.24, maxZoom: 1.1, duration: 550 })}><Scan size={17} /></button>}
          {graph && <button className="canvas-fullscreen-toggle" type="button" title={isFullscreen ? "Exit full screen" : "Enter full screen"} aria-label={isFullscreen ? "Exit full screen" : "Enter full screen"} onClick={() => void toggleFullscreen()}>
            {isFullscreen ? <Minimize2 size={17} /> : <Maximize2 size={17} />}
          </button>}
          <InspectorDrawer
            node={graph?.nodes.find((node) => node.id === selectedId) ?? null}
            nodes={graph?.nodes ?? []}
            edges={graph?.edges ?? []}
            onClose={() => { setSelectedId(null); setFocusMode(null); }}
            onSelectFile={(id) => {
              setSelectedId(id);
              setFocusMode("selection");
              centerOnNode(id);
            }}
          />
          </div>
        </div>

        <TimeMachineBar
          snapshots={snapshots}
          index={timelineIndex}
          playing={playing}
          onIndexChange={setTimelineIndex}
          onPlayingChange={setPlaying}
        />
        {guidedTourOpen && graph && <GuidedTourOverlay graph={graph} onStepChange={handleTourStepChange} onExit={() => { setGuidedTourOpen(false); setGuidedTourStep(null); }} />}
      </main>
    </div>
  );
}

interface CanvasProps {
  nodes: Node<FileNodeData>[];
  edges: Edge[];
  layoutVersion: number;
  onNodesChange: OnNodesChange<Node<FileNodeData>>;
  onEdgesChange: OnEdgesChange<Edge>;
  showTemporal: boolean;
  onShowTemporalChange: (show: boolean) => void;
  onNodeSelected: (id: string) => void;
}

function Canvas({ nodes, edges, layoutVersion, onNodesChange, onEdgesChange, showTemporal, onShowTemporalChange, onNodeSelected }: CanvasProps) {
  const flow = useReactFlow();
  useEffect(() => {
    if (nodes.length) void flow.fitView({ padding: 0.24, maxZoom: 1.1, duration: 550 });
  }, [flow, layoutVersion]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      onNodeClick={(_, node) => onNodeSelected(node.id)}
      onPaneClick={() => onNodeSelected("")}
      fitView
      fitViewOptions={{ padding: 0.24, maxZoom: 1.1 }}
      minZoom={0.15}
      maxZoom={1.8}
      proOptions={{ hideAttribution: true }}
      defaultEdgeOptions={{ interactionWidth: 18 }}
    >
      <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="#273449" />
      <Controls position="bottom-right" showFitView showInteractive={false} />
      <MiniMap position="bottom-left" pannable zoomable nodeColor={(node) => node.id === "" ? "#22d3ee" : "#3b6277"} maskColor="rgba(5, 10, 18, 0.72)" />
      <div className="temporal-toggle">
        <label><input type="checkbox" checked={showTemporal} onChange={(event) => onShowTemporalChange(event.target.checked)} />Temporal coupling</label>
        <span className="temporal-toggle__line" />
      </div>
    </ReactFlow>
  );
}

function App() {
  return (
    <ReactFlowProvider>
      <Workspace />
    </ReactFlowProvider>
  );
}

export default App;
