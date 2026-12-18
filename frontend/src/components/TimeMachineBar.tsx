import { useEffect } from "react";
import { Pause, Play, Rewind } from "lucide-react";
import type { TimelineSnapshot } from "../types/graph";

interface TimeMachineBarProps {
  snapshots: TimelineSnapshot[];
  index: number;
  playing: boolean;
  onIndexChange: (index: number) => void;
  onPlayingChange: (playing: boolean) => void;
}

function TimeMachineBar({
  snapshots,
  index,
  playing,
  onIndexChange,
  onPlayingChange,
}: TimeMachineBarProps) {
  const current = snapshots[index];
  const max = Math.max(0, snapshots.length - 1);

  useEffect(() => {
    if (!playing || snapshots.length < 2) return;
    const timer = window.setInterval(() => {
      if (index >= snapshots.length - 1) {
        onPlayingChange(false);
      } else {
        onIndexChange(index + 1);
      }
    }, 1200);
    return () => window.clearInterval(timer);
  }, [index, onIndexChange, onPlayingChange, playing, snapshots.length]);

  return (
    <section className="timebar" aria-label="Repository history timeline">
      <div className="timebar__brand">
        <div className="timebar__icon"><Rewind size={16} /></div>
        <div>
          <strong>TIME MACHINE</strong>
          <span>{snapshots.length ? `${snapshots.length} snapshots` : "No history loaded"}</span>
        </div>
      </div>
      <button
        className="timebar__play"
        type="button"
        aria-label={playing ? "Pause timeline" : "Play timeline"}
        disabled={snapshots.length < 2}
        onClick={() => onPlayingChange(!playing)}
      >
        {playing ? <Pause size={16} fill="currentColor" /> : <Play size={16} fill="currentColor" />}
      </button>
      <div className="timebar__slider-wrap">
        <div className="timebar__range-labels"><span>OLDEST</span><span>HEAD</span></div>
        <input
          aria-label="Commit timeline"
          className="timebar__slider"
          type="range"
          min={0}
          max={max}
          step={1}
          value={Math.min(index, max)}
          disabled={snapshots.length === 0}
          onChange={(event) => onIndexChange(Number(event.target.value))}
        />
      </div>
      <div className="timebar__commit">
        {current ? (
          <>
            <div className="timebar__commit-line">
              <code>{current.commit_hash}</code>
              <time>{new Date(current.date).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}</time>
            </div>
            <p title={current.message}>{current.message || "Commit snapshot"}</p>
          </>
        ) : (
          <p className="timebar__empty">Analyze a repository to explore its history</p>
        )}
      </div>
      <div className="timebar__step">{snapshots.length ? `${index + 1} / ${snapshots.length}` : "— / —"}</div>
    </section>
  );
}

export default TimeMachineBar;
