# ChronoGraph --- Codex Evidence Pack

**Project:** ChronoGraph --- Interactive Codebase Architecture Mapper,
Bug Hotspot Radar & Breaking-Change Simulator\
**Repository:** https://github.com/Arpita-Biradar/ChronoGraph\
**Live frontend:** https://chrono-graph-six.vercel.app/\
**Backend API documentation:**
https://chronograph-api.onrender.com/docs\
**Development workflow:** ChatGPT Codex in Work mode, directed through
20 documented prompts\
**Evidence basis:** `codex-prompt(1).docx`, containing the 20 prompts
and the corresponding Codex response summaries supplied by the
developer.

> **Evidence note:** This pack records what is explicitly documented in
> the supplied prompt/output transcript. A Codex response saying a
> change was made or a check passed is reported as transcript evidence,
> not as an independent audit of the current deployed code. Where the
> transcript says a test was not run, that limitation is preserved.

---

## 1. Project overview

ChronoGraph helps developers understand unfamiliar codebases by
combining static source analysis with Git-history signals. It presents
an interactive architecture graph, identifies files with high change
activity, estimates downstream impact, and provides guided exploration
and change-simulation assistance.

The backend uses Python, FastAPI, GitPython, Tree-sitter and NetworkX.
The frontend uses React, TypeScript, Vite, React Flow, ELKjs and Monaco
Editor. An optional OpenAI-powered co-pilot is paired with a
deterministic fallback so core explanations and simulations can still
return structured results when an API key is unavailable.

The project is a decision-support tool: blast radius is an estimate
based on the analyzed dependency graph, hotspot scores are heuristic
indicators, and simulated changes are previews---not proof that a change
will or will not break a system.

## 2. Codex workflow and human direction

The developer used ChatGPT Codex in Work mode and supplied 20
task-oriented prompts. The prompts progressively moved from backend
scaffolding to repository mining, AST parsing, graph construction, API
endpoints, frontend development, refinements, health metrics,
guided-tour functionality, Git preparation, deployment configuration,
documentation and agent instructions.

The developer supplied detailed acceptance criteria in each prompt:
target file paths, function and endpoint contracts, data shapes, UI
behavior, constraints on files to modify, and explicit verification
commands. Codex returned implementation summaries and, in several cases,
verification results or limitations. The developer then issued follow-up
prompts to address observed problems, including shallow-clone history
handling, TypeScript import resolution, UI layout issues and a frontend
build error.

This is evidence of an iterative human-directed coding workflow. The
transcript does not provide a complete record of every click, internal
reasoning trace, or model/reasoning-effort selection, so those details
are intentionally not claimed here.

## 3. Eight lifecycle stages

### Stage 1 --- Understand

**Objective:** Establish the product structure, data model and technical
requirements before expanding the application.

**Documented Codex work:** - Prompt 1 established the backend directory
structure and dependency list. - Prompts 2--4 specified the Git-history,
AST, graph and API responsibilities. - Prompt 9 defined the frontend
data contracts (`GraphNode`, `GraphEdge`, `TimelineSnapshot`,
`RepoGraphData`, demo and AI response interfaces). - Prompt 20 asked
Codex to inspect the actual project architecture before writing
`AGENTS.md`.

**Evidence of developer direction:** Prompts specified exact folders,
filenames, method signatures, JSON keys, dependency choices and
behavior.

**Evidence status:** Documented in Prompts 1--4, 9 and 20.

### Stage 2 --- Plan

**Objective:** Break the product into bounded, verifiable implementation
tasks.

**Documented Codex work:** - Backend tasks were separated into Git
mining, AST parsing, graph building and FastAPI integration. - The
frontend was divided into typed API clients, layout utilities, graph
components, timeline, hotspot sidebar and inspector drawer. - Later
prompts isolated specific upgrades: cached demo repositories, AI
fallback, repository health metrics, migration-diff display and guided
story mode. - Prompts 16--20 explicitly constrained repository
preparation and documentation changes to avoid unintended application
changes.

**Evidence of developer direction:** The 20 prompts describe an
incremental implementation sequence rather than one broad request to
generate the entire application.

**Evidence status:** Documented by the sequence and scope of Prompts
1--20. No separate formal planning document or architecture decision
record is included in the supplied transcript.

### Stage 3 --- Build

**Objective:** Implement the backend analysis pipeline, interactive
frontend and supporting project capabilities.

**Backend implementation recorded:** - FastAPI application structure and
dependencies. - `GitMiner`: shallow clone, up to 100 commits, code-file
filtering, bug-fix commit signals, authorship, temporal coupling and ten
timeline snapshots. - `ASTParser`: Tree-sitter parsing, LOC and symbol
extraction, raw imports and internal dependency resolution. -
`GraphBuilder`: NetworkX directed graph, heuristic hotspot score, import
and temporal edges, downstream blast-radius estimates and a 60-node
output cap. - API routes: `/api/health`, `/api/analyze`, `/api/demos`,
`/api/explain-node`, `/api/simulate-change` and `/api/generate-tour`. -
Cached demo analysis for `ky`, `flask` and `click`. - Optional
`gpt-4o-mini` integration with deterministic structural fallback. -
Additional metrics: circular dependency detection, bus-factor flags and
a repository health score. - Simulation patch previews and five-step
graph-guided tour data.

**Frontend implementation recorded:** - Vite React + TypeScript setup
and typed graph/API contracts. - React Flow canvas with ELK layout. -
File nodes with hotspot styling, search, demo selection and blast-radius
highlighting. - Time Machine timeline and hotspot ranking sidebar. -
Inspector drawer with AI diagnosis, impact simulation and Monaco source
view. - Monaco DiffEditor migration preview and copy-patch control. -
Repository health modal and `ARCHITECTURE.md` export. - Guided Story
Mode with five steps, camera focus and navigation controls.

**Evidence status:** Prompts 1--15 and their Codex response summaries
document these implementation tasks. The transcript is evidence of the
reported work; this pack does not independently inspect every source
file.

### Stage 4 --- Test

**Objective:** Verify key behavior, catch defects and correct
regressions.

**Checks explicitly recorded in the transcript:** - Prompt 4: Uvicorn
started; `/api/health` returned `{"status":"ok"}`; `/api/analyze`
succeeded against `kennethreitz/samplemod` with 5 nodes, 4 edges and 10
snapshots. - Prompt 6: TypeScript/TSX and Python import-resolution
sample cases were verified, including a `.js` import specifier resolving
to a `.ts` file. - Prompt 7: cache seeding succeeded; `ky.json`,
`click.json` and `flask.json` were generated and reloaded; cached nodes
included code snippets and recent commits. - Prompt 8: Swagger/OpenAPI
exposed the AI routes; both returned valid fallback JSON with the API
key disabled. - Prompt 10: frontend production build succeeded, with a
bundle-size advisory. - Prompt 11: frontend build succeeded with zero
TypeScript errors, with a bundle-size warning. - Prompt 12: regenerated
demo caches, checked excluded test paths and representative filtering
cases, and reported a successful frontend build. - Prompt 17: frontend
build failed because a guided-tour candidate had a union type that did
not safely expose `.id`. - Prompt 18: Codex added a guard and reported
`npm run build` succeeded with zero TypeScript/build errors; non-fatal
Vite warnings remained.

**Important unrun checks:** - Prompt 2: sample Git-history analysis was
not run because the workspace had no Git history to analyze. - Prompt 3:
tests were not run. - Prompt 5: tests were not run after the
shallow-clone fix. - Prompt 9: production build was not run at that
stage. - Prompt 13: backend changes and regenerated caches were
reported, but no separate automated test suite result is recorded. -
Prompt 14: no build or tests were run after the frontend health/diff
changes. - Prompt 15: no build or tests were run after Guided Story Mode
was added.

**Testing limitation:** Prompt 20's `AGENTS.md` response states that no
automated test suite is configured and distinguishes available checks
from tests. Therefore, this project should not be described as having
comprehensive automated test coverage.

### Stage 5 --- Review and refine

**Objective:** Use observed defects and UI behavior to improve
implementation quality.

**Documented review/fix cycles:** - Prompt 5 addressed a shallow-clone
boundary error (`fatal: bad object`) by adding fallback handling for
commits whose parent is unavailable in the shallow history, and
improving Windows temporary-directory cleanup. - Prompt 6 addressed
TypeScript/JavaScript ESM import resolution, including `.js`/`.jsx`
specifiers that correspond to `.ts`/`.tsx` source files, plus regex
fallback extraction. - Prompt 12 applied five targeted refinements:
sidebar scroll containment, test-file exclusion, Bezier edges, temporal
coupling off by default, visible search input and more Monaco editor
space. - Prompt 17 exposed a TypeScript build failure in
`GuidedTourOverlay.tsx`; Prompt 18 added a type/truthiness guard and
recorded a successful subsequent build. - Prompt 14 added a safe
migration diff and copy-patch UI, plus repository health reporting.

**Evidence status:** Prompts 5, 6, 12, 14, 17 and 18 show iterative
refinement and a documented failure/fix cycle.

### Stage 6 --- Secure

**Objective:** Reduce avoidable risks around secrets, repository cloning
and agent-driven modifications.

**Security-related requirements and safeguards recorded:** - Prompt 2
specified a shallow clone and a 45-second timeout. - Prompt 4 required
temporary-directory cleanup in a `finally` block. - Prompt 5 requested
permission-aware cleanup for read-only `.git` files on Windows. - Prompt
8 specified environment-based `OPENAI_API_KEY` loading and graceful
fallback when the key is missing or an API call fails. - Prompt 16 added
root `.gitignore` rules for `.env`, `.env.*`, `node_modules/`, build
output and Python virtual-environment/cache artifacts, while
intentionally keeping cached demo JSON tracked. - Prompt 20 requested
security guidance for GitHub cloning and API keys in `AGENTS.md`, and
Codex reported that these guidelines were documented.

**Security limitations and review points:** - The transcript reports
CORS configured with `allow_origins=["*"]`; production deployments
should restrict this to trusted frontend origins. - The transcript does
not establish a completed security audit, penetration test, dependency
vulnerability scan or private-repository authorization flow. -
Repository cloning should remain bounded by time/resource limits. The
transcript does not independently prove all resource-exhaustion cases
are handled. - Do not claim that cloned code is executed; the documented
workflow describes source analysis, but a full runtime isolation audit
is not present in this evidence.

**Evidence status:** Security requirements and repository hygiene are
documented. Independent security validation is not demonstrated.

### Stage 7 --- Deploy

**Objective:** Prepare and publish a usable web application.

**Documented deployment work:** - Prompt 16 prepared Git tracking and
ignore rules. - Prompt 17 configured the frontend API base URL through
`VITE_API_URL`, with a localhost fallback and trailing-slash
normalization; it also checked backend dependencies and CORS
configuration. - Prompt 18 fixed the build issue found during deployment
preparation and recorded a successful production build. - Prompt 19
created a root README containing the live demo URLs, feature overview,
stack, structure and local setup instructions. - The project is
presented with a Vercel frontend and Render backend: - Frontend:
https://chrono-graph-six.vercel.app/ - Backend docs:
https://chronograph-api.onrender.com/docs

**Deployment caveat:** The README prompt records that the Render free
tier may sleep after inactivity and take approximately 30--50 seconds to
wake. This is a hosting limitation, not an application feature.

**Evidence status:** Deployment URLs and deployment configuration are
recorded in the supplied project documentation/prompt transcript. This
evidence pack does not perform a fresh availability check of the live
services.

### Stage 8 --- Automate

**Objective:** Reduce repeated manual work and make common workflows
repeatable.

**Automation/repeatability documented:** - `backend/seed_cache.py`
automates analysis and cache generation for the three demo repositories
(`ky`, `flask`, `click`). - `/api/demos` exposes available cached
repositories to the frontend. - The frontend auto-loads the `ky` demo on
startup. - The Time Machine provides a play/pause control to step
through sampled snapshots. - The Guided Tour fetches five
backend-generated steps and includes a client-side fallback. - The AI
co-pilot uses a deterministic fallback when the API key is absent or the
model call fails. - README and `AGENTS.md` document setup, run commands,
project structure and safe Codex workflows.

**Automation limitation:** The supplied transcript does not show a CI/CD
workflow, automated test pipeline, scheduled repository analysis, GitHub
PR bot or autonomous monitoring job. Deployment to Vercel/Render is
documented, but the exact deployment automation mechanism is not
established here. The evidence therefore supports repeatable application
workflows and cache generation---not a claim of a complete CI/CD or
autonomous-agent pipeline.

## 4. Prompt-by-prompt evidence index

---

                        Prompt Main task             Lifecycle relevance

---

                             1 Backend structure and Understand, Plan,
                               dependencies          Build

                             2 Git history mining    Build
                               and timeline
                               snapshots

                             3 Tree-sitter AST       Build
                               parsing and import
                               resolution

                             4 NetworkX graph,       Build, Test
                               hotspot scoring,
                               FastAPI endpoints

                             5 Shallow-clone diff    Review, Secure
                               fallback and Windows
                               cleanup

                             6 TypeScript/TSX        Review, Test
                               parsing and
                               import-resolution fix

                             7 Source snippets,      Build, Test, Automate
                               recent commits and
                               cached demos

                             8 AI co-pilot, API      Build, Test,
                               endpoints and         Resilience
                               deterministic
                               fallback

                             9 React/TypeScript      Plan, Build
                               frontend foundation

                            10 Graph canvas, search, Build, Test
                               timeline and hotspots

                            11 Inspector, AI         Build, Test
                               diagnosis, impact
                               simulator and source
                               viewer

                            12 UI refinements,       Review, Test
                               production-only
                               filtering and cache
                               regeneration

                            13 Health metrics, patch Build
                               previews and
                               guided-tour API

                            14 Migration diff UI,    Build, Review
                               health report and
                               architecture export

                            15 Guided Story Mode     Build, Automate

                            16 Git initialization    Secure, Deploy
                               and `.gitignore`

                            17 Render/Vercel         Deploy, Test
                               deployment
                               configuration and
                               build check

                            18 Fix TypeScript build  Review, Test
                               failure and rerun
                               build

                            19 README and local      Deploy, Understand
                               setup/deployment
                               documentation

                            20 `AGENTS.md` project   Understand, Secure,
                               instructions and      Automate
                               security guidance

---

## 5. Technical stack recorded in the prompts

**Backend** - Python - FastAPI and Uvicorn - GitPython - Tree-sitter,
tree-sitter-python, tree-sitter-javascript and later
tree-sitter-typescript - NetworkX - Pydantic - OpenAI Python SDK
(`gpt-4o-mini`) and python-dotenv

**Frontend** - React - TypeScript - Vite - Tailwind CSS -
`@xyflow/react` (React Flow) - ELKjs - `@monaco-editor/react` - Lucide
React icons

**Hosting** - Vercel frontend - Render backend

## 6. Engineering decisions and honest limitations

- **Hybrid analysis:** deterministic Git and AST signals build the
  graph; AI is used for natural-language explanation and simulation
  assistance.
- **Bounded history:** Git mining is limited to the last 100 commits
  in the documented prompt.
- **Sampled timeline:** the Time Machine uses ten evenly spaced commit
  snapshots, not every historical commit.
- **Graph size:** the output is capped at 60 nodes for readability.
- **Heuristic risk signals:** hotspot score and health score are
  project-defined metrics, not calibrated probabilities.
- **Estimated blast radius:** downstream reachability is based on the
  extracted import graph; it cannot guarantee runtime impact.
- **Patch previews:** deterministic fallback previews are
  source-preserving suggestions, not guaranteed correct migrations.
- **No automated test suite:** the `AGENTS.md` response explicitly
  records that no automated test suite is configured.
- **Security validation:** no independent security audit is included
  in the supplied evidence.
- **Model settings:** the transcript names `gpt-4o-mini` for the
  application's optional API integration. It does not identify the
  ChatGPT Codex model version or reasoning-effort setting used during
  the Work-mode sessions. Those must be supplied from actual
  session/account evidence if the competition requires them.

## 7. Evidence still worth attaching to the submission

To strengthen the pack without inventing claims, attach: 1. The original
`codex-prompt(1).docx` containing the 20 prompts and Codex outputs. 2.
GitHub repository URL and commit history. 3. Screenshot or recording of
the deployed ChronoGraph frontend. 4. Screenshot of the backend
Swagger/OpenAPI routes. 5. Terminal screenshot of the final successful
`npm run build`. 6. Screenshots of the Render and Vercel deployment
dashboards, if available. 7. The actual `AGENTS.md` and README from the
repository. 8. Actual Codex session model/reasoning information, only if
visible in the session records.

## 8. Submission summary

ChronoGraph was developed through 20 iterative, task-specific prompts in
ChatGPT Codex Work mode. The documented workflow spans project
understanding, incremental planning, backend and frontend
implementation, targeted debugging, build and API verification,
repository hygiene, deployment preparation and developer documentation.
The strongest evidence is the detailed prompt/output sequence, the
shallow-clone and import-resolution fixes, the build failure followed by
a verified fix, and the repeatable demo-cache and fallback workflows.

The evidence also records limitations honestly: several tasks were not
tested at the time, no automated test suite is configured, security
validation is not independently demonstrated, and the transcript does
not establish the Codex model/reasoning-effort settings. This
distinction keeps the submission credible and defensible.
