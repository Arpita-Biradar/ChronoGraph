import { useMemo, type CSSProperties } from "react";
import { ChevronRight, FileCode2, Folder, Grid2X2, Network, PanelsTopLeft, Workflow } from "lucide-react";
import type { GraphEdge, GraphNode } from "../types/graph";
import "./RepoViews.css";

export type RepoView = "graph" | "treemap" | "matrix" | "tree";

const views = [
  { id: "graph", label: "Graph", description: "Dependency links", icon: Network },
  { id: "treemap", label: "Treemap", description: "Files sized by code, colored by risk", icon: PanelsTopLeft },
  { id: "matrix", label: "Matrix", description: "File coupling grid", icon: Grid2X2 },
  { id: "tree", label: "Tree", description: "Folder hierarchy", icon: Workflow },
] as const;

export function ViewSwitcher({ view, onChange }: { view: RepoView; onChange: (view: RepoView) => void }) {
  return (
    <nav className="view-switcher" aria-label="Repository views">
      <div className="view-switcher__buttons">
        {views.map(({ id, label, description, icon: Icon }) => (
          <button key={id} type="button" aria-pressed={view === id} title={description} onClick={() => onChange(id)}>
            <Icon size={15} aria-hidden="true" />{label}
          </button>
        ))}
      </div>
      <span className="view-switcher__description">{views.find((item) => item.id === view)?.description}</span>
    </nav>
  );
}

interface RepoViewsProps {
  view: Exclude<RepoView, "graph">;
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export default function RepoViews({ view, nodes, edges, selectedId, onSelect }: RepoViewsProps) {
  return (
    <section className="repo-view" aria-label={views.find((item) => item.id === view)?.label}>
      {nodes.length === 0 ? <p className="repo-view__empty">No files in this snapshot.</p> :
        view === "treemap" ? <Treemap nodes={nodes} selectedId={selectedId} onSelect={onSelect} /> :
        view === "matrix" ? <Matrix nodes={nodes} edges={edges} selectedId={selectedId} onSelect={onSelect} /> :
        <FileTree nodes={nodes} selectedId={selectedId} onSelect={onSelect} />}
    </section>
  );
}

function Treemap({ nodes, selectedId, onSelect }: Pick<RepoViewsProps, "nodes" | "selectedId" | "onSelect">) {
  const maxRisk = Math.max(1, ...nodes.map((node) => node.hotspot_score));
  const weighted = [...nodes].sort((a, b) => b.loc - a.loc || a.id.localeCompare(b.id));
  return <>
    <div className="repo-view__legend"><span>Area = lines of code</span><span className="repo-view__gradient" />Low to high hotspot</div>
    <div className="treemap"><TreemapBranch nodes={weighted} maxRisk={maxRisk} selectedId={selectedId} onSelect={onSelect} depth={0} /></div>
  </>;
}

function TreemapBranch({ nodes, maxRisk, selectedId, onSelect, depth }: Pick<RepoViewsProps, "nodes" | "selectedId" | "onSelect"> & { maxRisk: number; depth: number }) {
  if (nodes.length === 1) {
    const node = nodes[0];
    const risk = Math.max(0, node.hotspot_score / maxRisk);
    const style = { "--tile-color": `hsl(${190 - risk * 170} 56% ${24 + risk * 7}%)` } as CSSProperties;
    return <button type="button" className="treemap__tile" style={style} aria-pressed={selectedId === node.id}
      title={`${node.id} · ${node.loc} lines · hotspot ${node.hotspot_score.toFixed(1)}`} onClick={() => onSelect(node.id)}>
      <strong>{node.id.split("/").at(-1)}</strong><small>{node.loc} lines</small>
    </button>;
  }
  const weight = (node: GraphNode) => Math.max(1, node.loc);
  const total = nodes.reduce((sum, node) => sum + weight(node), 0);
  let split = 1;
  let left = weight(nodes[0]);
  while (split < nodes.length - 1 && Math.abs(total / 2 - (left + weight(nodes[split]))) < Math.abs(total / 2 - left)) {
    left += weight(nodes[split++]);
  }
  return <div className={`treemap__branch${depth % 2 ? " treemap__branch--column" : ""}`}>
    <div style={{ flex: `${left} 1 0%` }}><TreemapBranch nodes={nodes.slice(0, split)} maxRisk={maxRisk} selectedId={selectedId} onSelect={onSelect} depth={depth + 1} /></div>
    <div style={{ flex: `${total - left} 1 0%` }}><TreemapBranch nodes={nodes.slice(split)} maxRisk={maxRisk} selectedId={selectedId} onSelect={onSelect} depth={depth + 1} /></div>
  </div>;
}

function Matrix({ nodes, edges, selectedId, onSelect }: Omit<RepoViewsProps, "view">) {
  const links = useMemo(() => {
    const result = new Map<string, Set<GraphEdge["type"]>>();
    for (const edge of edges) {
      const key = JSON.stringify([edge.source, edge.target]);
      const kinds = result.get(key) ?? new Set<GraphEdge["type"]>();
      kinds.add(edge.type);
      result.set(key, kinds);
    }
    return result;
  }, [edges]);
  return <>
    <div className="repo-view__legend"><span>Rows → columns</span><i className="matrix-key matrix-key--import" />Import <i className="matrix-key matrix-key--temporal" />Co-change <i className="matrix-key matrix-key--both" />Both</div>
    <div className="matrix-scroll">
      <table className="coupling-matrix">
        <thead><tr><th scope="col">File</th>{nodes.map((node) => <th key={node.id} scope="col">
          <button type="button" title={node.id} aria-label={`Select ${node.id}`} aria-pressed={selectedId === node.id} onClick={() => onSelect(node.id)}>{node.id.split("/").at(-1)}</button>
        </th>)}</tr></thead>
        <tbody>{nodes.map((row) => <tr key={row.id}>
          <th scope="row"><button type="button" title={row.id} aria-pressed={selectedId === row.id} onClick={() => onSelect(row.id)}>{row.id}</button></th>
          {nodes.map((col) => {
            const kinds = links.get(JSON.stringify([row.id, col.id]));
            const kind = kinds?.has("import") ? kinds.has("temporal") ? "both" : "import" : kinds?.has("temporal") ? "temporal" : "";
            return <td key={col.id} className={`matrix-cell${kind ? ` matrix-cell--${kind}` : ""}`}>
              {kind && <button type="button" aria-label={`${row.id} to ${col.id}: ${kind}; select ${col.id}`} title={`${row.id} → ${col.id} (${kind})`} onClick={() => onSelect(col.id)} />}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </>;
}

interface FolderNode { folders: Map<string, FolderNode>; files: GraphNode[] }

function FileTree({ nodes, selectedId, onSelect }: Pick<RepoViewsProps, "nodes" | "selectedId" | "onSelect">) {
  const root = useMemo(() => {
    const root: FolderNode = { folders: new Map(), files: [] };
    for (const node of nodes) {
      let folder = root;
      for (const part of node.id.split("/").slice(0, -1)) {
        let child = folder.folders.get(part);
        if (!child) { child = { folders: new Map(), files: [] }; folder.folders.set(part, child); }
        folder = child;
      }
      folder.files.push(node);
    }
    return root;
  }, [nodes]);
  return <div className="file-tree"><TreeBranch folder={root} selectedId={selectedId} onSelect={onSelect} /></div>;
}

function TreeBranch({ folder, selectedId, onSelect }: Pick<RepoViewsProps, "selectedId" | "onSelect"> & { folder: FolderNode }) {
  return <div className="file-tree__branch">
    {[...folder.folders].sort(([a], [b]) => a.localeCompare(b)).map(([name, child]) =>
      <details key={name} open><summary><ChevronRight size={13} className="file-tree__chevron" /><Folder size={16} />{name}</summary>
        <TreeBranch folder={child} selectedId={selectedId} onSelect={onSelect} />
      </details>)}
    {[...folder.files].sort((a, b) => a.id.localeCompare(b.id)).map((node) =>
      <button key={node.id} type="button" title={node.id} aria-pressed={selectedId === node.id} onClick={() => onSelect(node.id)}>
        <FileCode2 size={15} /><span>{node.id.split("/").at(-1)}</span><small>{node.loc} lines</small>
      </button>)}
  </div>;
}
