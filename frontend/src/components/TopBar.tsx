import { type FormEvent } from "react";
import { Activity, ArrowUpRight, Compass, GitBranch, LoaderCircle, Search, Sparkles } from "lucide-react";
import type { DemoRepo } from "../types/graph";

interface TopBarProps {
  demos: DemoRepo[];
  repoUrl: string;
  loading: boolean;
  search: string;
  onRepoUrlChange: (value: string) => void;
  onAnalyze: (repoUrl?: string) => void;
  onSearchChange: (value: string) => void;
  onGuidedTour: () => void;
  guidedTourDisabled?: boolean;
}

function TopBar({
  demos,
  repoUrl,
  loading,
  search,
  onRepoUrlChange,
  onAnalyze,
  onSearchChange,
  onGuidedTour,
  guidedTourDisabled = false,
}: TopBarProps) {
  const demoOrder = ["ky", "flask", "click"];
  const orderedDemos = [...demos].sort((left, right) => {
    const leftName = left.name.split("/").at(-1) ?? left.name;
    const rightName = right.name.split("/").at(-1) ?? right.name;
    return demoOrder.indexOf(leftName) - demoOrder.indexOf(rightName);
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onAnalyze();
  }

  return (
    <header className="topbar">
      <div className="topbar__brand">
        <div className="brand-mark"><GitBranch size={19} strokeWidth={2.2} /></div>
        <div>
          <div className="brand-title">Chrono<span>Graph</span></div>
          <div className="brand-caption"><Activity size={10} /> CODEBASE INTELLIGENCE</div>
        </div>
      </div>

      <div className="topbar__center">
        <form className="repo-form" onSubmit={submit}>
          <GitBranch className="repo-form__icon" size={15} />
          <input
            aria-label="GitHub repository URL"
            placeholder="Paste a GitHub repository URL…"
            value={repoUrl}
            onChange={(event) => onRepoUrlChange(event.target.value)}
          />
          <button type="submit" disabled={loading || !repoUrl.trim()}>
            {loading ? <LoaderCircle className="spin" size={15} /> : <ArrowUpRight size={15} />}
            {loading ? "Analyzing" : "Analyze Repo"}
          </button>
        </form>
        <div className="demo-pills" aria-label="Demo repositories">
          <span className="demo-pills__label">QUICK LOAD</span>
          {orderedDemos.map((demo) => {
            const shortName = demo.name.split("/").at(-1) ?? demo.name;
            return (
              <button
                className="demo-pill"
                key={demo.repo_url}
                type="button"
                title={demo.description}
                onClick={() => onAnalyze(demo.repo_url)}
              >
                {shortName}
              </button>
            );
          })}
          <button className="guided-tour-launch" type="button" disabled={guidedTourDisabled} onClick={onGuidedTour}><Sparkles size={13} /><Compass size={14} />Guided Tour</button>
        </div>
      </div>

      <div className="canvas-search canvas-search--open">
        <Search size={15} />
        <input
          aria-label="Search files and functions"
          placeholder="Search files or functions..."
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
        />
      </div>
    </header>
  );
}

export default TopBar;
