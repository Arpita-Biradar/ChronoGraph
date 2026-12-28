# ChronoGraph — Interactive Codebase Architecture Mapper, Bug Hotspot Radar & Breaking-Change Simulator

Explore how a repository is connected, where changes are risky, and which files may be affected by a proposed change.
ChronoGraph combines source structure and Git history in an interactive, time-aware map with AI-assisted explanations and impact simulation.

## Live Demo

- **Frontend (Vercel):** https://chrono-graph-six.vercel.app/
- **Backend API (Render):** https://chronograph-api.onrender.com/docs

The Render free tier sleeps after inactivity, so the first load may take about 30–50 seconds to wake up.

## Key Features

- **Pre-cached demos:** Explore `ky`, `flask`, and `click` without waiting for a fresh repository analysis.
- **AST and dependency mapping:** Tree-sitter parses Python, JavaScript, TypeScript, and TSX structure and resolves imports between tracked files.
- **Git history and hotspot scoring:** See commit activity, bug-fix activity, contributors, and file-level hotspot scores.
- **NetworkX blast radius:** Follow dependency reachability to understand which downstream files may be affected.
- **Time Machine:** Use the timeline slider to explore repository snapshots and historical graph changes.
- **AI Diagnosis and Impact Simulator:** Get file explanations and simulate proposed changes. Deterministic analysis and suggested patches remain available when an OpenAI API key is not configured or AI requests fail.
- **Monaco DiffEditor:** Review generated safe-migration patches as side-by-side diffs.
- **Five-step Guided Tour:** Walk through notable hotspots, dependency reach, cycles, and ownership warnings.
- **Health Score modal:** Review health score, circular dependencies, and bus-factor warnings, then download an `ARCHITECTURE.md` report.

## GraphRAG Q&A & Evaluation Benchmark

ChronoGraph v2 extends the static AST + Git dependency graph (`Tree-sitter` + `NetworkX`) into a **GraphRAG Codebase Q&A engine** (`POST /api/ask-repo`) backed by an automated 18-question evaluation suite (`backend/eval/run_eval.py`) across `ky`, `flask`, and `click`.

| Method | Recall@5 | Hit@5 | Groundedness | Avg Latency |
|---|---:|---:|---:|---:|
| Baseline (Vector/Keyword only) | 77.8% | 94.4% | 100% | 48.78 ms |
| GraphRAG (Naive 1-hop expansion) | 75.0% | 88.9% | 100% | 34.08 ms |
| **GraphRAG (Reranked Hybrid)** | **86.1%** | **100%** | **100%** | **29.62 ms** |

### Key Ablation Finding
- **Initial Regression:** Naive 1-hop expansion initially dropped Recall@5 (`77.8%` → `75.0%`), and an uncalibrated `+0.25` graph boost + `hub_penalty` dropped it to `58.3%` by displacing core hub files (e.g., `source/core/Ky.ts`, `src/flask/cli.py`, `src/click/testing.py`).
- **Fix:** Removing `hub_penalty`, normalizing candidate similarity scores, locking the top semantic seed node, and applying a light `+0.08` 1-hop tie-breaker boost raised **Recall@5 to 86.1%** and **Hit@5 to 100%** while maintaining **100% citation groundedness** (zero hallucinated file paths).

## Tech Stack

| Area | Technologies |
| --- | --- |
| Backend API | Python, FastAPI, Uvicorn, Pydantic |
| Repository analysis | GitPython, Git, Tree-sitter, NetworkX |
| AI assistance | OpenAI Python SDK (optional; deterministic fallback included) |
| Frontend | React, TypeScript, Vite |
| Visualization and UI | React Flow, ELK.js, Monaco Editor, Tailwind CSS, Lucide |
| Deployment | Render (backend), Vercel (frontend) |

## Project Structure

```text
ChronoGraph/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI endpoints and CORS configuration
│   │   ├── ast_parser.py    # Tree-sitter structure and import analysis
│   │   ├── git_miner.py     # Repository cloning and Git history analysis
│   │   ├── graph_builder.py # NetworkX graph, hotspot and health metrics
│   │   └── ai_copilot.py    # AI explanations, simulations and fallbacks
│   ├── cached_repos/        # Precomputed ky, flask and click graph data
│   ├── requirements.txt
│   └── seed_cache.py        # Regenerate demo cache data
└── frontend/
    ├── src/
    │   ├── api/             # Backend API client
    │   ├── components/      # Graph controls, inspector, tour and timeline
    │   ├── utils/           # Graph layout helpers
    │   ├── App.tsx
    │   └── types/
    ├── package.json
    └── vite.config.ts
```

## Local Setup

### Requirements

- Python 3.10 or newer
- Node.js and npm
- Git installed and available on `PATH` for analyzing uncached repositories
- An OpenAI API key is optional; without it, deterministic diagnosis and simulation fallbacks are used.

### Backend

From the repository root, create and activate a virtual environment, then install the backend packages:

```bash
cd backend
python -m venv .venv
```

Activate it with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS/Linux, then run:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at http://127.0.0.1:8000 and its interactive docs at http://127.0.0.1:8000/docs. To enable OpenAI assistance, set `OPENAI_API_KEY` in the backend process environment.

### Frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open the local Vite URL printed in the terminal. The frontend defaults to `http://127.0.0.1:8000` for the API. To use another backend URL, set `VITE_API_URL` before starting or building the frontend, for example:

```bash
VITE_API_URL=https://your-backend.example.com npm run build
```

In Windows PowerShell, set it for the current session with `$env:VITE_API_URL = "https://your-backend.example.com"` before running the npm command.
