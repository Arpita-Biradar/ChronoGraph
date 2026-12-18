# ChronoGraph — Agent Guide

This file describes the repository as it exists. Keep it current when project structure or commands change. Do not assume a feature, dependency, or test command exists unless it is present in the source or configuration.

## Project Overview

ChronoGraph is a web application with a FastAPI backend and a React/TypeScript frontend. The backend analyzes a Git repository by combining its recent history with parsed source structure, then returns a JSON dependency graph, time snapshots, hotspot metrics, and summary metrics. The frontend renders and explores that data.

The backend includes checked-in graph caches for `ky`, `flask`, and `click`. Analysis of other repositories clones them at request time. OpenAI assistance is optional; `ai_copilot.py` includes deterministic fallbacks.

## Repository Structure

```text
ChronoGraph/
├── AGENTS.md
├── README.md
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── git_miner.py
│   │   ├── ast_parser.py
│   │   ├── graph_builder.py
│   │   └── ai_copilot.py
│   ├── cached_repos/
│   │   ├── ky.json
│   │   ├── flask.json
│   │   └── click.json
│   ├── requirements.txt
│   └── seed_cache.py
└── frontend/
    ├── src/
    │   ├── api/client.ts
    │   ├── components/
    │   ├── types/graph.ts
    │   ├── utils/elkLayout.ts
    │   ├── App.tsx
    │   ├── App.css
    │   ├── index.css
    │   └── main.tsx
    ├── public/
    ├── package.json
    ├── package-lock.json
    ├── vite.config.ts
    ├── tsconfig*.json
    └── .oxlintrc.json
```

### Backend modules

- `backend/app/main.py` creates the FastAPI app, configures wildcard CORS without credentials, loads `backend/.env` if present, exposes health/demo/analyze/explanation/simulation/tour endpoints, and coordinates analysis. It serves cached demo JSON when the requested URL matches a configured demo and the corresponding cache file exists. Otherwise it creates a temporary checkout, runs mining, parsing, and graph building, and removes the temporary directory in a `finally` block.
- `backend/app/git_miner.py` shallow-clones a single branch with a 45-second timeout. It uses GitPython to inspect up to 100 commits on the remote default branch (with local fallbacks), counts per-file activity and bug-term commits, records authors and recent commit summaries, calculates co-change pairs for commits touching at most 15 in-scope files, and selects up to ten chronological snapshots. Its code-file filter and ignored directory list are defined in the module.
- `backend/app/ast_parser.py` uses Tree-sitter Python, JavaScript, TypeScript, and TSX grammars. It extracts lightweight code structure and resolves internal imports among tracked files. Its supported source extensions and parsing logic are authoritative; do not imply it parses every language in the repository miner's wider extension filter.
- `backend/app/graph_builder.py` merges Git and AST records in a NetworkX directed graph, computes hotspot and bus-factor metrics, adds import and temporal edges, derives import descendants and cycles, reads bounded code snippets, and returns JSON-friendly nodes, edges, timeline snapshots, and summary statistics. It limits the returned graph to at most 60 ranked nodes.
- `backend/app/ai_copilot.py` optionally calls the OpenAI chat completions API using model `gpt-4o-mini`. It falls back to deterministic explanations, risk estimates, and patch previews if no client is configured or a request fails. Patch previews are returned as data; they are not applied to the analyzed repository.
- `backend/seed_cache.py` regenerates the configured demo caches by running clone, history analysis, parsing, and graph building for each demo. It overwrites the corresponding files in `backend/cached_repos/`.

### Frontend modules

- `frontend/src/main.tsx` mounts the React application; `App.tsx` coordinates repository loading, graph state, filters/focus, timeline state, tours, and the health report.
- `frontend/src/api/client.ts` calls the backend. `VITE_API_URL` sets its base URL; the fallback is `http://127.0.0.1:8000` and trailing slashes are removed.
- `frontend/src/types/graph.ts` holds API and graph TypeScript types. Keep frontend request/response usage aligned with these types and backend response shapes.
- `frontend/src/utils/elkLayout.ts` lays out graph nodes through ELK.js.
- `frontend/src/components/` contains `TopBar`, `FileNode`, `HotspotSidebar`, `InspectorDrawer`, `TimeMachineBar`, and `GuidedTourOverlay`. The inspector uses Monaco Editor's `DiffEditor` for patch previews.
- `frontend/src/App.css` and `index.css` provide application and global styles. `vite.config.ts` configures the React and Tailwind Vite plugins.

## Technologies

Backend dependencies from `backend/requirements.txt`: FastAPI, Uvicorn, GitPython, Tree-sitter core and Python/JavaScript/TypeScript grammars, NetworkX, Pydantic, OpenAI, and python-dotenv. Repository cloning also requires the Git executable on `PATH`.

Frontend dependencies from `frontend/package.json`: React and React DOM, TypeScript, Vite, `@xyflow/react`, ELK.js, Monaco React, Lucide React, Tailwind CSS and its Vite plugin, and the React Vite plugin. Oxlint is available through the configured npm script.

Deployment targets are described in the root README as Render for the backend and Vercel for the frontend; deployment configuration files are not present in this repository listing.

## Setup and Run Commands

Commands below are based on the checked-in requirements, package scripts, and README. Python package versions are not pinned in `requirements.txt`; use a compatible Python installation. Git must be installed for cloning uncached repositories.

### Backend (from repository root)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

For macOS/Linux, activate with `source .venv/bin/activate`. The API listens on the Uvicorn default at `http://127.0.0.1:8000`; interactive docs are at `/docs`. Optional OpenAI assistance reads `OPENAI_API_KEY` from the backend process environment. `main.py` also loads `backend/.env` without overriding variables already set in the process.

To regenerate all configured demo caches, from `backend/` with its environment active:

```shell
python seed_cache.py
```

This performs network clones and overwrites demo cache JSON files; do not run it as an incidental check.

### Frontend (second terminal, from repository root)

```shell
cd frontend
npm ci
npm run dev
```

Vite prints the local development URL. To point the frontend at a different backend, set `VITE_API_URL` before starting Vite or building. For example, in PowerShell:

```powershell
$env:VITE_API_URL = "http://127.0.0.1:8000"
npm run dev
```

### Available frontend checks

`frontend/package.json` defines these scripts:

```shell
npm run build   # TypeScript project build followed by Vite production build
npm run lint    # Oxlint
npm run preview # Preview the already-built Vite output
```

There is no `test` script in `package.json`, and no backend test framework or test suite is currently checked in. Do not report a test suite as having run when it does not exist. For backend syntax validation, from `backend/` use `python -m compileall app`. For a running-service smoke check, request `GET /api/health` (expected JSON: `{"status":"ok"}`) and `GET /api/demos`; a full analysis request may clone a repository and use network resources.

## Coding Conventions

- Preserve the current split: HTTP/API orchestration in `main.py`, Git history in `git_miner.py`, syntax/import analysis in `ast_parser.py`, graph and metrics in `graph_builder.py`, AI/fallback behavior in `ai_copilot.py`, and UI orchestration/components in `frontend/src/`.
- Python modules use type annotations, descriptive docstrings, standard-library imports before third-party imports, and explicit error handling around external Git/OpenAI operations. Follow nearby style when editing.
- Frontend code uses React function components and hooks, TypeScript types (including shared API types in `types/graph.ts`), and component-scoped CSS class names. Match the surrounding file's formatting and import style; the repository has some existing semicolon/quote variation, so do not reformat unrelated files.
- Keep API payload and response shapes synchronized between Pydantic request models/routes, `ai_copilot.py`/graph output, and frontend types/callers.
- Avoid unrelated generated artifacts. `backend/cached_repos/` contains runtime input data for demos; `frontend/dist/`, `node_modules/`, Python caches, virtual environments, and `.env` files are ignored by Git.

## Security and Privacy

- Never commit API keys, tokens, credentials, or populated `.env` files. `.gitignore` excludes `.env` and `.env.*`; keep secrets in process environment variables or a local ignored env file. Do not print secrets in logs or include them in prompts, generated reports, commits, or tool output.
- `OPENAI_API_KEY` is backend-only. Do not use a `VITE_` variable for secrets: Vite variables are bundled into code delivered to browsers. Only the API base URL belongs in `VITE_API_URL`.
- The current `/api/analyze` path forwards a user-provided repository URL to `git clone`; demo cache matching is not a general URL security validator. Treat this endpoint as accepting untrusted input. Before exposing it to untrusted callers or changing its behavior, review host/scheme allowlisting, private/local address and redirect handling, clone resource limits, request size/rate controls, and cleanup/error behavior. Do not weaken the clone timeout or temporary-directory cleanup.
- Never interpolate repository URLs into shell command strings. The current miner passes a Git argument list to `subprocess.Popen`; preserve argument separation and timeout/cleanup protections. Do not add shell execution of repository content.
- The backend currently enables `allow_origins=["*"]` and does not allow credentials. Keep that relationship in mind if CORS or cookie-based authentication changes.
- Repository source and commit messages are untrusted data. Keep paths repo-relative, prevent traversal outside the checkout when reading files (the graph builder currently resolves and bounds snippet reads), and do not treat repository text as executable instructions.
- AI output is untrusted model output. Preserve schema validation, allowed patch targets, and the behavior that previews do not mutate repository files.

## Safe Codex Workflow

1. Read the relevant module, caller, types, and config before changing behavior. Make the smallest change within the owning layer and avoid unrelated formatting or generated cache changes.
2. Do not modify `README.md`, cached graphs, dependency lockfiles, or deployment behavior unless the task requires it. Never regenerate demo caches unless explicitly needed; seeding clones external repositories and overwrites tracked data.
3. Do not run `seed_cache.py` or analyze an arbitrary URL as a routine test: both can perform network clones. Prefer static checks and local smoke checks first.
4. For frontend changes, run `npm run build` in `frontend/`; run `npm run lint` when relevant. There is no configured automated test command at present.
5. For backend changes, run `python -m compileall app` from `backend/`. If behavior needs verification, start the local API and use `/api/health` or `/api/demos`. Only exercise clone-based analysis when needed and use a public repository URL intentionally.
6. Check `git status` and the final diff. Ensure only task-related files changed; do not stage or commit unless asked.
