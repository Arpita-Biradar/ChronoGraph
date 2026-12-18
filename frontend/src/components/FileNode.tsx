import { memo } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import { FileCode2 } from "lucide-react";
import type { GraphNode } from "../types/graph";

export interface FileNodeData extends GraphNode, Record<string, unknown> {
  focusState?: "selected" | "blast" | "match" | "dim" | "normal";
}

function FileNode({ data: rawData, selected }: NodeProps) {
  const data = rawData as unknown as FileNodeData;
  const score = Number(data.hotspot_score) || 0;
  const tone = score >= 60 ? "critical" : score >= 30 ? "active" : "stable";
  const pathParts = data.id.split("/");
  const basename = pathParts.pop() || data.id;
  const folder = pathParts.join("/") || ".";

  return (
    <article
      className={`file-node file-node--${tone} ${selected || data.focusState === "selected" ? "is-selected" : ""} ${
        data.focusState === "blast" ? "is-blast" : ""
      } ${data.focusState === "dim" ? "is-dimmed" : ""} ${
        data.focusState === "match" ? "is-search-match" : ""
      }`}
      title={data.id}
    >
      <Handle type="target" position={Position.Left} className="file-node__handle" />
      <div className="file-node__folder">{folder}</div>
      <div className="file-node__heading">
        <span className="file-node__icon"><FileCode2 size={16} /></span>
        <strong>{basename}</strong>
      </div>
      <div className="file-node__stats">
        <span><b>{data.loc.toLocaleString()}</b> LOC</span>
        <span><b>{data.commit_count.toLocaleString()}</b> commits</span>
      </div>
      <div className="file-node__footer">
        <span className="file-node__status"><i />{tone === "critical" ? "Bug Hotspot" : tone === "active" ? "Active Churn" : "Stable"}</span>
        <span className="file-node__score">{Math.round(score)}</span>
      </div>
      <Handle type="source" position={Position.Right} className="file-node__handle" />
    </article>
  );
}

export default memo(FileNode);
