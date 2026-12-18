import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Flame, Search } from "lucide-react";
import type { GraphNode } from "../types/graph";

interface HotspotSidebarProps {
  nodes: GraphNode[];
  selectedId: string | null;
  onSelect: (nodeId: string) => void;
}

function HotspotSidebar({ nodes, selectedId, onSelect }: HotspotSidebarProps) {
  const [collapsed, setCollapsed] = useState(false);
  const topFiles = useMemo(
    () => [...nodes].sort((left, right) => right.hotspot_score - left.hotspot_score).slice(0, 10),
    [nodes],
  );

  return (
    <aside className={`hotspot-sidebar ${collapsed ? "hotspot-sidebar--collapsed" : ""}`}>
      <button
        className="sidebar-toggle"
        type="button"
        aria-label={collapsed ? "Expand hotspot sidebar" : "Collapse hotspot sidebar"}
        onClick={() => setCollapsed((value) => !value)}
      >
        {collapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
      </button>
      {!collapsed && (
        <>
          <div className="sidebar-heading">
            <span className="sidebar-heading__icon"><Flame size={16} /></span>
            <div><strong>Hotspots</strong><small>FILES TO WATCH</small></div>
          </div>
          {topFiles.length ? (
            <ol className="hotspot-list">
              {topFiles.map((node, index) => {
                const tone = node.hotspot_score >= 60 ? "critical" : node.hotspot_score >= 30 ? "active" : "stable";
                const fileName = node.id.split("/").at(-1) ?? node.id;
                return (
                  <li key={node.id}>
                    <button
                      className={`hotspot-item ${selectedId === node.id ? "is-selected" : ""}`}
                      type="button"
                      onClick={() => onSelect(node.id)}
                      title={node.id}
                    >
                      <span className="hotspot-item__rank">{String(index + 1).padStart(2, "0")}</span>
                      <span className="hotspot-item__main">
                        <span className="hotspot-item__name">{fileName}</span>
                        <span className="hotspot-item__path">{node.id.includes("/") ? node.id.slice(0, node.id.lastIndexOf("/")) : "root"}</span>
                        <span className={`hotspot-item__bar hotspot-item__bar--${tone}`}>
                          <i style={{ width: `${Math.max(3, Math.min(100, node.hotspot_score))}%` }} />
                        </span>
                      </span>
                      <span className={`hotspot-item__score hotspot-item__score--${tone}`}>{Math.round(node.hotspot_score)}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
          ) : (
            <div className="sidebar-empty"><Search size={18} /><span>Analyze a repository to see its most active files.</span></div>
          )}
          <div className="sidebar-footnote">RANKED BY CHANGE ACTIVITY</div>
        </>
      )}
    </aside>
  );
}

export default HotspotSidebar;
