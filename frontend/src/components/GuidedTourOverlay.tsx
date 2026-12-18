import { useEffect, useState } from "react";
import { Compass, LoaderCircle, Sparkles, X } from "lucide-react";
import { generateTour } from "../api/client";
import type { RepoGraphData, TourStep } from "../types/graph";

interface GuidedTourOverlayProps {
  graph: RepoGraphData;
  onStepChange: (step: TourStep | null) => void;
  onExit: () => void;
}

function fallbackTour(graph: RepoGraphData): TourStep[] {
  const sorted = [...graph.nodes].sort((a, b) => b.hotspot_score - a.hotspot_score);
  const bugHotspot = [...graph.nodes].sort((a, b) => b.bug_fix_count - a.bug_fix_count)[0];
  const broadest = [...graph.nodes].sort((a, b) => b.blast_radius.length - a.blast_radius.length)[0];
  const cycleFile = graph.summary_stats.circular_dependencies?.[0]?.[0];
  const busFile = graph.summary_stats.bus_factor_files?.[0];
  const candidates = [
    { id: bugHotspot?.id, badge: "HIGHEST BUG HOTSPOT", title: "Start with the recurring fixes", narration: bugHotspot ? `${bugHotspot.id} has ${bugHotspot.bug_fix_count} recorded bug fixes. Its history makes it a useful first stop.` : "Review the files with the most bug-fix activity." },
    { id: broadest?.id, badge: "WIDEST BLAST RADIUS", title: "See where changes can spread", narration: broadest ? `Changes here can reach ${broadest.blast_radius.length} downstream files, making this a key architectural junction.` : "Trace how dependencies connect across the repository." },
    { id: cycleFile, badge: "CIRCULAR DEPENDENCY", title: "Follow the import cycle", narration: cycleFile ? `This file is part of a detected circular dependency: ${graph.summary_stats.circular_dependencies?.[0]?.join(" → ")}.` : "Inspect how this area connects to neighboring modules." },
    { id: busFile, badge: "BUS-FACTOR WARNING", title: "Find concentrated ownership", narration: busFile ? `${busFile} has a single-author contribution warning. Consider spreading context across the team.` : "Look at the files with concentrated maintenance activity." },
    { id: sorted[0]?.id, badge: "TOP HOTSPOT", title: "Finish at the busiest code", narration: sorted[0] ? `${sorted[0].id} has the highest hotspot score in this repository (${sorted[0].hotspot_score.toFixed(1)}).` : "Explore the repository's busiest code." },
  ];
  const used = new Set<string>();
  return candidates.map((candidate, index) => {
    const node = (typeof candidate.id === "string" && candidate.id.length > 0
      ? graph.nodes.find((item) => item.id === candidate.id && !used.has(item.id))
      : undefined)
      ?? sorted.find((item) => !used.has(item.id))
      ?? sorted[0];
    if (node) used.add(node.id);
    return { step_number: index + 1, node_id: node?.id ?? "", badge: candidate.badge, title: candidate.title, narration: candidate.narration };
  });
}

function GuidedTourOverlay({ graph, onStepChange, onExit }: GuidedTourOverlayProps) {
  const [steps, setSteps] = useState<TourStep[]>([]);
  const [index, setIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const step = steps[index];

  useEffect(() => {
    let active = true;
    setLoading(true);
    generateTour(graph).then((result) => {
      const usableSteps = result.steps.filter((item) => graph.nodes.some((node) => node.id === item.node_id)).slice(0, 5);
      if (active) setSteps(usableSteps.length ? usableSteps : fallbackTour(graph));
    }).catch(() => {
      if (active) setSteps(fallbackTour(graph));
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [graph]);

  useEffect(() => { onStepChange(step ?? null); }, [step, onStepChange]);

  function exit() { onStepChange(null); onExit(); }

  if (loading) return <div className="guided-tour-card guided-tour-card--loading"><LoaderCircle className="spin" size={17} /> Building your 60-second story…<button type="button" aria-label="Exit tour" onClick={exit}><X size={15} /></button></div>;
  if (!step) return null;

  return <section className="guided-tour-card" aria-label="Guided repository tour">
    <div className="guided-tour-card__top"><span><Sparkles size={13} /> 60-SECOND STORY</span><span>Step {index + 1} of {steps.length}</span><button type="button" aria-label="Exit tour" onClick={exit}><X size={15} /></button></div>
    <div className="guided-tour-card__badge"><Compass size={12} />{step.badge}</div>
    <h2>{step.title}</h2>
    <p>{step.narration}</p>
    <footer><button type="button" className="guided-tour-card__exit" onClick={exit}>Exit Tour</button><div><button type="button" disabled={index === 0} onClick={() => setIndex((value) => value - 1)}>Previous</button><button type="button" className="guided-tour-card__next" disabled={index === steps.length - 1} onClick={() => setIndex((value) => value + 1)}>Next <span>→</span></button></div></footer>
  </section>;
}

export default GuidedTourOverlay;
