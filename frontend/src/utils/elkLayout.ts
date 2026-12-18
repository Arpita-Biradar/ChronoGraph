import ELK from "elkjs/lib/elk.bundled.js";
import type { Edge, Node } from "@xyflow/react";

const elk = new ELK();

export type LayoutDirection = "DOWN" | "RIGHT";

export async function getLayoutedElements<NodeData extends Record<string, unknown> = Record<string, unknown>>(
  nodes: Node<NodeData>[],
  edges: Edge[],
  direction: LayoutDirection = "DOWN",
): Promise<{ nodes: Node<NodeData>[]; edges: Edge[] }> {
  const isHorizontal = direction === "RIGHT";
  const graph = await elk.layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": isHorizontal ? "RIGHT" : "DOWN",
      "elk.layered.spacing.nodeNodeBetweenLayers": "90",
      "elk.spacing.nodeNode": "36",
      "elk.edgeRouting": "ORTHOGONAL",
    },
    children: nodes.map((node) => ({
      id: node.id,
      width: node.width ?? node.measured?.width ?? 220,
      height: node.height ?? node.measured?.height ?? 112,
    })),
    edges: edges.map((edge, index) => ({
      id: edge.id || `edge-${index}-${edge.source}-${edge.target}`,
      sources: [edge.source],
      targets: [edge.target],
    })),
  });

  const positions = new Map(
    (graph.children ?? []).map((node) => [node.id, { x: node.x ?? 0, y: node.y ?? 0 }]),
  );

  return {
    nodes: nodes.map((node) => ({
      ...node,
      position: positions.get(node.id) ?? { x: 0, y: 0 },
    })),
    edges,
  };
}
