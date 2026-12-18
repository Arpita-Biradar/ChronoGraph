import { useEffect, useMemo, useState } from "react";
import Editor, { DiffEditor } from "@monaco-editor/react";
import { AlertTriangle, ArrowDownLeft, ArrowUpRight, Bot, Code2, Copy, GitCommit, LoaderCircle, Play, Sparkles, X } from "lucide-react";
import { explainNode, simulateChange } from "../api/client";
import type { GraphEdge, GraphNode, NodeExplanation, SimulationResult } from "../types/graph";

type Tab = "diagnosis" | "impact" | "source";
interface InspectorDrawerProps {
  node: GraphNode | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
  onClose: () => void;
  onSelectFile: (id: string) => void;
}

function InspectorDrawer({ node, nodes, edges, onClose, onSelectFile }: InspectorDrawerProps) {
  const [tab, setTab] = useState<Tab>("diagnosis");
  const [explanation, setExplanation] = useState<NodeExplanation | null>(null);
  const [explainError, setExplainError] = useState("");
  const [explainLoading, setExplainLoading] = useState(false);
  const [change, setChange] = useState("");
  const [simulation, setSimulation] = useState<SimulationResult | null>(null);
  const [simulationError, setSimulationError] = useState("");
  const [simulating, setSimulating] = useState(false);
  const [showDiff, setShowDiff] = useState(false);
  const [copiedPatch, setCopiedPatch] = useState("");

  const upstream = useMemo(() => node ? edges.filter((edge) => edge.type === "import" && edge.target === node.id).map((edge) => edge.source) : [], [edges, node]);
  const downstream = useMemo(() => node ? edges.filter((edge) => edge.type === "import" && edge.source === node.id).map((edge) => edge.target) : [], [edges, node]);
  const related = useMemo(() => [...new Set([...upstream, ...downstream])].map((id) => nodes.find((item) => item.id === id)).filter((item): item is GraphNode => Boolean(item)), [nodes, upstream, downstream]);

  useEffect(() => {
    if (!node) return;
    let active = true;
    setTab("diagnosis"); setExplanation(null); setExplainError(""); setSimulation(null); setSimulationError(""); setChange(""); setShowDiff(false); setExplainLoading(true);
    explainNode(node, related).then((result) => { if (active) setExplanation(result); }).catch((error: unknown) => { if (active) setExplainError(error instanceof Error ? error.message : "Could not explain this file."); }).finally(() => { if (active) setExplainLoading(false); });
    return () => { active = false; };
  }, [node, related]);

  if (!node) return null;
  const selectedNode = node;
  const language = /\.tsx?$/.test(node.id) ? "typescript" : /\.jsx?$/.test(node.id) ? "javascript" : /\.py$/.test(node.id) ? "python" : "plaintext";
  const prompts = ["Make the main entry function async", "Change retry delay to exponential backoff", "Add validation for invalid inputs"];

  async function runSimulation() {
    if (!change.trim()) return;
    setSimulating(true); setSimulationError("");
    try { setSimulation(await simulateChange(selectedNode, change.trim(), downstream.map((id) => nodes.find((item) => item.id === id)).filter((item): item is GraphNode => Boolean(item)))); }
    catch (error) { setSimulationError(error instanceof Error ? error.message : "Simulation failed."); }
    finally { setSimulating(false); }
  }

  return <aside className="inspector" aria-label="AI Copilot and source inspector">
    <header className="inspector__header">
      <div className="inspector__eyebrow"><span><Sparkles size={13} /> AI CO-PILOT</span><button className="inspector__close" type="button" aria-label="Close inspector" onClick={onClose}><X size={17} /></button></div>
      <h2 title={node.id}>{node.id}</h2>
      <div className="inspector__stats"><span><b>{node.hotspot_score.toFixed(0)}</b> hotspot</span><span><b>{node.commit_count}</b> commits</span><span><b>{node.bug_fix_count}</b> bug fixes</span></div>
      <div className="inspector__blast"><AlertTriangle size={13} /> {node.blast_radius.length} downstream files affected</div>
    </header>
    <nav className="inspector__tabs" aria-label="Inspector tabs">
      {([ ["diagnosis", "AI Diagnosis", Bot], ["impact", "Impact Simulator", Play], ["source", "Source Code", Code2] ] as const).map(([id, label, Icon]) => <button key={id} type="button" className={tab === id ? "is-active" : ""} onClick={() => setTab(id)}><Icon size={14} />{label}</button>)}
    </nav>
    <div className={`inspector__body${tab === "impact" ? " inspector__body--impact" : ""}`} key={node.id + tab}>
      {tab === "diagnosis" && <>
        {explainLoading && <div className="inspector__loading"><LoaderCircle className="spin" size={18} />Analyzing file architecture…</div>}
        {explainError && <p className="inspector__error">{explainError}</p>}
        {explanation && <><section className="inspector__role"><span>ARCHITECTURAL ROLE</span><strong>{explanation.architectural_role}</strong></section><section className="inspector__section"><h3>Summary</h3><p>{explanation.summary}</p></section><section className="inspector__section"><h3>Hotspot diagnosis</h3><p>{explanation.hotspot_diagnosis}</p></section><section className="inspector__section"><h3>Key responsibilities</h3><ul>{explanation.key_responsibilities.map((item, index) => <li key={`${index}-${item}`}>{item}</li>)}</ul></section></>}
        <section className="inspector__section"><h3>Connected files</h3><div className="inspector__neighbors"><NeighborGroup title="UPSTREAM" items={upstream} Icon={ArrowUpRight} onSelect={onSelectFile} /><NeighborGroup title="DOWNSTREAM" items={downstream} Icon={ArrowDownLeft} onSelect={onSelectFile} /></div></section>
      </>}
      {tab === "impact" && <>
        <section className="inspector__section"><h3>What are you changing?</h3><p>Describe a hypothetical change to estimate its effect across the repository.</p><textarea value={change} onChange={(event) => setChange(event.target.value)} placeholder="e.g. Change retry delay calculation to exponential backoff" rows={4} />
          <div className="inspector__prompts">{prompts.map((prompt) => <button type="button" key={prompt} onClick={() => setChange(prompt)}>{prompt}</button>)}</div>
          <button className="inspector__simulate" type="button" disabled={!change.trim() || simulating} onClick={() => void runSimulation()}>{simulating ? <LoaderCircle className="spin" size={15} /> : <Play size={14} />}Simulate Blast Radius</button>
        </section>
        {simulationError && <p className="inspector__error">{simulationError}</p>}
        {simulation && <section className="inspector__results"><div className="inspector__risk"><h3>Simulation result</h3><span className={`risk-badge risk-badge--${simulation.risk_level.toLowerCase()}`}>{simulation.risk_level} RISK</span></div><p>{simulation.impact_summary}</p>{simulation.affected_files.map((file) => <article className="impact-card" key={file.file}><strong>{file.file}</strong><p>{file.reason}</p><small><b>Suggested fix</b> {file.suggested_fix}</small></article>)}{simulation.patches?.length ? <><button className="inspector__diff-toggle" type="button" onClick={() => setShowDiff((visible) => !visible)}>{showDiff ? "Hide Safe Migration Diff" : "View Safe Migration Diff"}</button>{showDiff && <div className="inspector__patches">{simulation.patches.map((patch) => <article className="inspector__patch" key={patch.file}><div className="inspector__patch-heading"><strong>{patch.file}</strong><button type="button" onClick={async () => { await navigator.clipboard.writeText(patch.patched_snippet); setCopiedPatch(patch.file); }}><Copy size={12} />{copiedPatch === patch.file ? "Copied" : "Copy Patch"}</button></div><div className="inspector__diff"><DiffEditor height="280px" language={language} theme="vs-dark" original={patch.original_snippet} modified={patch.patched_snippet} options={{ readOnly: true, minimap: { enabled: false }, renderSideBySide: true, scrollBeyondLastLine: false, fontSize: 11, automaticLayout: true }} /></div></article>)}</div>}</> : null}</section>}
      </>}
      {tab === "source" && <><section className="inspector__section inspector__commits"><h3><GitCommit size={15} /> Recent commits</h3>{node.recent_commits.length ? node.recent_commits.map((commit, index) => <p key={`${index}-${commit}`}>{commit}</p>) : <p>No recent commit messages available.</p>}</section><div className="inspector__editor"><Editor height="100%" language={language} theme="vs-dark" value={node.code_snippet || "// No source snippet available"} options={{ readOnly: true, minimap: { enabled: false }, scrollBeyondLastLine: false, fontSize: 12, padding: { top: 14 }, lineNumbers: "on", wordWrap: "on", automaticLayout: true }} /></div></>}
    </div>
  </aside>;
}

function NeighborGroup({ title, items, Icon, onSelect }: { title: string; items: string[]; Icon: typeof ArrowUpRight; onSelect: (id: string) => void }) {
  return <div className="inspector__neighbor-group"><span>{title}</span>{items.length ? items.map((id) => <button type="button" title={id} key={id} onClick={() => onSelect(id)}><Icon size={12} />{id.split("/").at(-1)}</button>) : <small>None found</small>}</div>;
}

export default InspectorDrawer;
