# Project progress

Milestone notes record the state at that milestone. Later phases implemented or changed several items listed as future work. See **Current capability classification** below for the current release.

## Current capability classification

Implemented:
- Read-only import/browse/refresh, indexed-file/blob access, Tree-sitter analysis for Python/JavaScript/TypeScript (including TSX), and unsupported/error statuses.
- SQLite BM25-style lexical search, provider-generated embeddings, revision-scoped embedding chunks, optional Qdrant, and hybrid lexical/semantic retrieval.
- LangGraph adaptive RAG with retrieval, synthesis, deterministic claim verification, citation validation, bounded retries, targeted symbol retrieval, and abstention.
- Revision-cached static repository graph with deduplication and resolved/unresolved edges; Sigma.js/Graphology visualization.
- Deterministic workflow plans and review-only LangGraph drafts with persistent approval states; approval never executes/applies patches.
- Phase 6.3 claim verification, architecture comparisons, dataset-quality/challenge analyses, performance/statistical validation, and human review API/UI.
- A separate default-disabled eight-tool read-only MCP server with allowlist, secret redaction/path protection, and local Ollama-only explanations.

Provider-dependent:
- Ollama, OpenAI/OpenAI-compatible chat/embeddings, and Qdrant require explicit configuration and availability probes.
- Explicit RAG providers are validated against their own configuration/availability; unavailable explicit providers fail rather than falling back, and paid providers are never selected implicitly. `/rag/query` maps invalid selections to 422 and unavailable selections to 409.
- `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` (default) rejects remote embedding providers before HTTP, preserving local Nomic embeddings.

Disabled by default:
- Cloud/OpenAI LLM use, remote embeddings under the local-only lock, the separate MCP server, live Qdrant operation, and Docker sandbox execution.

Experimentally evaluated:
- Hybrid/adaptive RAG, embeddings/retrieval, claim verification, workflow drafts, graph metrics, and Phase 6.2/6.3 analyses were evaluated locally. These are comparisons, not production-accuracy claims. Provider/OpenAI HTTP boundaries are mock-tested; live local behavior is integration/evaluation evidence.

Unimplemented:
- Autonomous tool use, code execution, sandboxing, patch/test execution, background/multi-agent orchestration, a general LLM hallucination scorer, a required external vector database, default cloud OpenAI, public deployment/OAuth/ChatGPT connector, and a broad new evaluation harness beyond the existing Phase 6.2/6.3 scripts.

## Completed milestones

### Day 1 — foundation

- FastAPI backend and React + TypeScript dashboard.
- Health endpoints, local Vite proxy, and development CORS.

### Day 2 — repository import

- Public GitHub URL validation and shallow bare cloning.
- Repository metadata and language detection.
- Imported content is not checked out or executed.

### Day 3 — persistent indexing and Code Explorer

- SQLite repository/file persistence, duplicate prevention, indexed-file APIs, and read-only previews.
- Hierarchical explorer, file search, language filters, syntax highlighting, and lazy loading.
- Strict shared filename eligibility: invalid UTF-8 paths, symlinks, submodules, and unsafe paths are excluded consistently.
- Verified 74 backend tests passing and a successful production frontend build on 2026-12-06.
- Remaining known limitation: imported repositories are public GitHub `HEAD` snapshots; non-UTF-8 filenames are intentionally unsupported.

### Day 4 — Tree-sitter code structure

- Added pinned Tree-sitter parsers for Python, JavaScript, and TypeScript, including TSX grammar selection.
- Extracted functions, classes, methods, imports, signatures, and source lines; malformed input reports errors while retaining partial symbols.
- Persisted file status and symbols in additive SQLite tables, tied to Git object IDs.
- Added per-file and repository indexing endpoints and a Code Explorer symbols panel with source-line navigation.
- Re-verified 84 backend tests passing and a successful production build on 2026-12-06.
- Frontend lint completes with no errors; it reports three React effect-state warnings in the Code Explorer.
- Latest main and lazy Code Explorer JavaScript assets: 244.24 kB and 133.71 kB.

### Day 5 — local repository code search

- Added persistent per-repository search documents keyed to indexed file revisions.
- Added explicit search-index and ranked search APIs backed by SQLite and local BM25-style text ranking.
- Search normalizes camelCase, snake_case, paths, source text, and stored symbol metadata.
- Added a Search view with repository selection, index building, ranked snippets, source lines, and revision filtering.
- Verified 88 backend tests passing and a successful production frontend build on 2026-12-06.
- Frontend lint completes with no errors; the existing three Code Explorer effect-state warnings remain.
- This milestone is lexical code search, not embedding-based semantic retrieval. Qdrant and model embeddings remained future work at that time; semantic retrieval was added in later phases. See Current capability classification.

### Day 6 — evidence-grounded repository assistant

- Added a read-only assistant endpoint that searches indexed repository context and returns source evidence with file and line locations.
- Added an Assistant dashboard view for repository selection and evidence-backed questions.
- No model provider, prompt sending, code generation, or repository modification was connected at that milestone. External LLM credentials and embedding services remained optional future integrations then; model-backed RAG was added later. See Current capability classification.
- Verified 90 backend tests passing and a successful production frontend build on 2026-12-06.

### Day 7 — repository workflow plans

- Added deterministic read-only plans for debugging, refactoring, and test workflows.
- Workflow plans reuse indexed search matches and do not execute or modify repository code.
- Added a Workflows dashboard view for repository, workflow kind, and behavior/symbol selection.
- Verified 93 backend tests passing and a successful production frontend build on 2026-12-06.
- LangGraph, model-backed workflow generation, and code/test execution remained future work at that time; review-only LangGraph drafts and approval states were added later, while execution remains unimplemented. See Current capability classification.

### Day 8 — approval-gated workflow runs

- Added persistent workflow runs with pending, approved, rejected, and cancelled states.
- Added explicit approve/reject decisions and an Activity dashboard showing the audit trail.
- Workflow approval changes only persisted state; it does not execute commands, edit files, or run imported code.
- Verified 94 backend tests passing and a successful production frontend build on 2026-12-06.
- Full orchestration, LangGraph, execution, and modification workflows remained future work at that time; review-only drafts and approval states were added later, while execution remains unimplemented. See Current capability classification.

### Day 9 — workspace evaluation

- Added a local evaluation summary covering repositories, indexed/readable/analyzed files, symbols, search documents, and workflow runs.
- Exposed the summary in the workspace Overview and through a read-only API.
- Verified 95 backend tests passing and a successful production frontend build on 2026-12-06.

### Day 10 — final local integration

- Integrated repository import, file preview, structure parsing, code search, evidence-grounded assistant, workflow plans, approvals, activity, and workspace coverage across FastAPI and React.
- Preserved the minimal dark developer-tool UI and read-only Git/source boundaries.

### Day 11 — production hardening status

- Completed local health checks, restricted development CORS, bounded source retrieval, strict Git filename validation, and explicit approval state.
- Authentication, a shared database, deployment configuration, and multi-user authorization remain future work.

### Day 12 — safe execution boundary

- Repository code is never checked out or executed; workflow runs can only remain pending, approved, or rejected.
- Docker isolation and command execution require a separate design and system approval.

### Day 13 — external model boundary

- Local code search and evidence-grounded assistance are implemented without model credentials.
- Embeddings, Qdrant, LangGraph, and external LLM providers remained unavailable at that milestone until explicitly configured and reviewed; configurable and live integrations were added later. See Current capability classification.

### Day 14 — verification and remaining limitations

- Verified the complete backend suite and production frontend build after final integration.
- Remaining work at that milestone was external and security-sensitive: model credentials, embedding/vector infrastructure, Docker sandboxing, deployment, and authentication. Later phases implemented configurable AI, local Ollama/Nomic embeddings, LangGraph review-only workflows, MCP, and the Phase 6 research dashboard; sandboxing, deployment, and multi-user authentication remain limitations. See Current capability classification.

### Day 15 — configurable AI providers and hybrid RAG foundation

- Added environment-backed configuration for Ollama and OpenAI-compatible LLM and embedding providers.
- Added real HTTP embedding generation and persistent SQLite embedding chunks keyed to repository paths and Git object revisions.
- Added provider/Qdrant health reporting; no provider is reported available unless a live probe succeeds.
- Added hybrid retrieval that combines lexical ranking with cosine similarity over real embeddings when embeddings are indexed.
- Added optional Qdrant HTTP collection, point upsert, filtered search, and graceful lexical fallback.
- Added repository RAG responses with source citations and explicit retrieval modes.
- Added provider, embedding-index, and RAG API/UI integration.
- Verified 98 backend tests passing and a successful production frontend build on 2026-12-06.
- Ollama, Docker, and Qdrant services are not installed or running in the current environment.
- Live model synthesis, real embeddings, and Qdrant retrieval remain externally blocked until a provider/service is started.

### Day 16 — live Ollama and LangGraph integration

- Installed Ollama `0.40.21` in the local environment and verified live model and embedding APIs.
- Verified `qwen2.5-coder:7b` chat synthesis and `nomic-embed-text` 768-dimensional embeddings.
- Indexed 159 real embedding chunks for the imported CodeForge-AI repository.
- Verified live hybrid RAG through FastAPI with citations and `retrieval_mode="hybrid"` under Ollama synthesis.
- Added pinned LangGraph `1.2.25` and a live retrieve/synthesize graph at `/rag/query`.
- Verified 99 backend tests passing and the production frontend build succeeding.
- Docker Desktop installation was attempted but blocked by an elevated installer exit code; Qdrant container startup was not performed.
- Qdrant and Docker sandbox execution remain external blockers. No host execution of imported repository code is enabled.

### Day 17 — LangGraph review-only agent drafts

- Added LangGraph orchestration for debugging, refactoring, and test-generation drafts.
- Added `/workflow/draft` to retrieve repository evidence, synthesize a model-backed draft, and return citations.
- The dashboard Workflows view now requests a review-only AI draft alongside deterministic steps.
- Drafts are never applied to files and are never executed.
- Verified 102 backend tests passing and a successful production frontend build.
- Live Ollama generated a grounded debugging draft from eight imported-repository evidence matches.
- Generated drafts for newly unimported/current-worktree terms correctly report no evidence instead of inventing matches.

## Current release-readiness update

### Day 18 — incremental refresh, local AI integration, and portfolio readiness

- Added indexed-commit metadata and additive SQLite migrations, explicit remote revision checks, and user-confirmed repository refresh. Refresh stages a new bare clone, updates only changed/deleted file metadata, invalidates derived data by foreign-key cascade, reindexes changed paths, and attempts rollback if the metadata transaction fails. Renames are delete-plus-add.
- Added frontend refresh status/confirmation/progress, user-visible latest-commit checks, and refreshed file state. Browser verification confirmed the current commit is displayed and the status API responds; no remote snapshot was replaced during UI testing.
- Integrated a semantic-search UI and endpoint backed by live Nomic embeddings, with repository/revision filtering and SQLite fallback. Added stale Qdrant point cleanup and collection vector-size/distance validation. Added tests for stale Qdrant hits falling back to current SQLite vectors and Qdrant collection compatibility.
- Hardened citations against missing paths/line anchors. Workflow retrieval now expands the matching source context and deduplicates files before model synthesis. Debug, refactor, and test drafts remain review-only and explicitly warn that model output can be wrong.
- Added persistent workflow draft details to the approval record and an additive migration. Approval still changes only audit state and never applies patches or executes tests.
- Added provider request error reporting, live OpenAI-compatible availability probing, safe provider-origin display, and effective context/output settings in Settings. Local defaults are 4,096 context tokens, 256 output tokens, and 12,000 retrieved-context characters for the RTX 3060 6 GB / 16 GB RAM target.
- Added the small reproducible hybrid retrieval scorer, local CI workflows, current architecture/roadmap/setup documentation, and portfolio demo/resume/interview notes.
- Full backend suite: **130 passed**. Frontend production build succeeded: main JS **263.65 kB** (79.46 kB gzip), lazy Code Explorer **135.68 kB** (45.36 kB gzip), CSS **20.67 kB** (4.61 kB gzip). `npm run lint` completed with four React `set-state-in-effect` warnings in Code Explorer.
- Browser smoke tests exercised hybrid semantic search, provider status, a live Ollama RAG answer with source citations and timing/context metrics, and live debug/refactor/test drafts. Generated drafts sometimes make unsupported suggestions; they are not safe to apply without human source review.
- Live local measurements and their limitations are recorded in [evaluation/README.md](../evaluation/README.md). One synthetic real embedding chunk (768 dimensions) indexed in 3,503.809 ms; one hybrid retrieval smoke case had recall@8 1.0 and reciprocal rank 0.5 in 13,724.175 ms. RAG and workflow latencies vary with model/cache state.
- Ollama `qwen2.5-coder:7b` and `nomic-embed-text` were reachable. Qdrant remained unavailable. Docker Desktop is not installed; installation requires administrator elevation. No attempt was made to bypass it, and no Qdrant live insertion/retrieval is claimed.
- Added a GitHub Actions workflow, but it has not run on GitHub because no push was made. No deployment, push, or merge occurred.

### Day 21+ — Research Upgrade Phases 5–9 (in progress on branch feature/research-upgrade)

Phases 1–4 (configurable AI providers, OpenAI multi-model support, adaptive RAG with claim
verification, frontend model selection/comparison) are complete on commit 02cf7e1:
- 172 backend tests passing; frontend typecheck, lint, and production build clean.
- OpenAI provider mock-tested (no paid calls); Ollama default preserved; embeddings local Nomic.
- Checkpoint 02cf7e1 created on feature/research-upgrade.

Phase 5 — Repository Intelligence Map (complete on checkpoint below):
- Backend: `/repositories/{id}/graph` endpoint returning files, symbols, and resolved
  imports/calls/tests edges from existing Tree-sitter analysis and git blobs.
  Builds nodes for readable files, functions, classes, methods, imports; edges for
  contains/imports/calls/tests. Unresolved relationships explicitly marked resolved=false.
- Frontend: Repository Intelligence Map view with Sigma.js + Graphology WebGL rendering,
  dark monochrome theme with purple function/class clusters, ForceAtlas2 layout,
  zoom/pan/drag, node inspection panel (file, lines, signature, revision), repository
  selector, search, node-type and resolved-edge filters, and "Ask about this node" AI
  integration via the existing adaptive RAG with claim verification.
- Performance: layout/render/build timing displayed; progressive node/edge filtering.
- Verification: 13 backend graph tests + 4 frontend unit tests; full suite 185 backend
  tests passing; frontend typecheck, lint, build, and tests all clean.
- Checkpoint created with commit hash below.

Phase 6 — Academic Research Evaluation (in progress on branch feature/research-upgrade):
- Dataset: 100 grounded questions (31 code_understanding, 20 dependency_analysis, 9 debugging,
  18 multi_file, 4 ambiguous, 14 nonexistent, 4 misleading) across fastapi (81) and
  CodeForge-AI (19), with reference files/lines, evidence, and 14 abstain-expected items.
  See evaluation/dataset.py and evaluation/METRICS.md.
- Benchmark harness (evaluation/benchmark.py): runs 4 architectures (LLM-only, semantic RAG,
  hybrid RAG, adaptive hybrid+verification) with real local Ollama qwen2.5-coder:7b /
  nomic-embed-text; incremental/resumable JSONL+CSV; per-row scoring (abstention,
  recall@K, MRR, citation precision/reference recall, unsupported-claim rate, latency,
  retries, tokens where reported). The full 100-question run remains resumable at
  30/100 questions (120/400 benchmark rows, 150/500 ablation rows; 630 configurations
  untouched, 0 errors). The preliminary n=30 subset and the Phase 6.1 after n=30 subset
  are complete on a frozen index.
- Preliminary n=30 baseline: hybrid/adaptive reference recall 0.4778, MRR 0.3747,
  citation precision 1.0; semantic-only/LLM-only recall 0.0; lexical-only 0.2667.
  All four nonexistent questions were answered (4 abstention misses, 0 false abstentions).
  Adaptive/full adaptive claims were 130/130 and 126/126 supported with 0 unsupported.
- Phase 6.1 after n=30 (frozen index, `evaluation/results/phase6.1/after/`):
  semantic_rag/semantic_only recall improved 0.0 -> 0.2722 after reindexing; hybrid_rag
  0.5111 (from 0.4778); adaptive 0.4667; full adaptive 0.4556. Adaptive abstained on
  7/30: 4 correct nonexistent abstentions, 3 false abstentions (`cu-002`, `am-001`,
  `am-003`), 0 misses, accuracy 0.9000 (before: 0 abstentions, 4 nonexistent misses,
  accuracy 0.8667). Adaptive claims 172 total / 143 supported / 29 unsupported
  (0.1686), with 2 blocking-claim rows; full adaptive 175 / 142 / 33 (0.1886), 2 blocking
  rows. `cu-002` is a dataset/snapshot mismatch: `get_path_params` is absent from the
  pinned `fastapi/routing.py` blob (`e29b1d58...`, 6963 lines), so its abstention is
  correct for this snapshot even though the dataset expects an answer. The after run
  writes only to `phase6.1/after/`; the main benchmark JSONL remains at 120/150 rows.
- Labelled verifier evaluation expanded (`evaluation/labelled_verifier_eval.py`):
  156 examples (88 dev / 68 held-out; 101 supported, 45 contradicted, 10
  insufficient_evidence), deterministic macro P/R/F1 1.0 on overall and both splits,
  0 failures. The original 20-example sanity set is retained in history. Labels come
  from the frozen snapshot/source for static claims and are manual for behavioural claims.
- Phase 6.1 retrieval/indexing fixes: BM25 index cache with revision keys, embedding
  availability/probe cache, batched embedding generation, NumPy matrix retrieval with a
  pure-Python fallback, and claim extraction/verification for file/symbol/line/import/
  snippet claims plus absence handling. fastapi reindexed to 13,891 embeddings / 4,598
  Python chunks; codeforge_ai to 548 / 272. Frozen manifest and reindex JSON are under
  `evaluation/results/phase6.1/`; `evaluation/run_after.py` verifies the frozen manifest
  before each after-run.
- Analysis/reports: `evaluation/analysis_preliminary.py` for the n=30 baseline and
  `evaluation/analysis_after.py` for the before/after comparison, CSVs, charts, and
  `evaluation/reports/PHASE6.1_AFTER_REPORT.md` / `AFTER_FINDINGS_SUMMARY.md`.
  Documented limitations: Ollama reports 0 token usage (latency/context_chars measured);
  the full 100-question benchmark is incomplete; n=30 is stratified, not proportional;
  no significance testing; the 20-example verifier set is superseded by the 156-example
  expansion; and `cu-002` is a dataset/snapshot mismatch.
- Checkpoint: 2d3544c (preliminary n=30 evaluation and research artifacts). Subsequent
  checkpoints include the Phase 6.1 after-run and expanded verifier, the full Phase 6.2 run
  and reports, the Phase 7 dashboard verification, and the Phase 6.3 validation/review work.
  Full 100-question run and 630 configurations remain untouched; no push/merge/deploy.

Phase 6.3 — Independent validation and human answer-correctness review: verified the 900
saved Phase 6.2 answers with the deterministic claim verifier (735 verified, 165 no-claims,
0 errors; 3,518 claims: 2,430 supported, 179 contradicted, 909 insufficient; 564 rows with
original counts absent, 5 verified original-vs-fresh disagreements), analyzed dataset quality
(72/648 applicable, 28/252 flagged, 14 incomplete, 6 questions / 7 missing pinned paths),
created and validated an isolated 36-question challenge set (24 difficult / 12 nonexistent),
benchmarked cold/warm cache and graph behavior (NumPy absent, pure-Python fallback), ran
paired question-level bootstrap validation (110 comparisons: 16 improvements, 31 degradations,
63 inconclusive; 2,000 resamples, seed 20261220), and added a human review API/store plus a
Research validation frontend view. Added a separate Phase 6.3 SQLite review store, rubric
validation, CSV export, and frontend tests; the full backend suite passed 226/226 and the
frontend suite/build/lint passed 22/22 with a clean lint and production build. A Playwright
check rendered 25 queue rows with all summary/quality/statistical sections and no page errors.
The Phase 6.2 report now reports development (720 rows) and held-out (180 rows) separately;
live `workspace/codeforge.db` was restored from the frozen snapshot and matches SHA256
`c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`. No push/merge/deploy.
Local tags `phase6.2-report` and `phase6.3` point to this checkpoint commit.

Phase 7.1 + Phase 8 — Integration corrections and MCP foundation: fixed the direct
`/api/evaluation/experiments` 404 by making the `/api` prefix compatibility middleware
unconditional; verified canonical, `/api`, Vite proxy, and production-token routes (401 without
token, 200 with it). Added revision-aware graph persistence in a separate
`workspace/codeforge_graph.db`, keyed by HEAD plus the full file object-ID set, with refresh
invalidation; 32 graph/refresh tests pass, including cache reuse and post-refresh rebuild.
Expanded the human review API tests to 6 (pending/CSV no invented rubric, valid update, invalid
rubric/missing reviewer, unknown/duplicate key rejection, persistence across clients, upsert) and
verified the real UI: saved cu-001/llm_only as correct, reload showed reviewed/correct, CSV had
900 rows with one reviewed and pending rows empty, then cleaned up to 900 pending. Generated
architecture-specific Phase 6.3 results from the same fresh verification pass: 8 unique
architectures (llm_only appears in both suites, 200 rows), with unsupported/not-contradicted
rates and suite/config/split detail; this is automated, not human correctness. Added a separate
default-disabled `mcp_server/` using the official MCP SDK 2.4.0 with eight read-only tools,
explicit repository allowlist, secret exclusion/redaction, file-boundary checks, Ollama-only
explanation, Streamable HTTP bearer auth, loopback/default security, local/HTTP client tests,
and docs/MCP.md. Six MCP tests pass, including disabled startup, HTTP token/remote guards,
stdio/HTTP clients, allowlist rejection, `.env` exclusion, redaction, and Ollama-backed
explain_code. The manual `mcp_server.client_test` also verified list_repositories/get_file_content.
Full backend suite: 238 passed; frontend: 22/22 Vitest, clean lint,
production build passed; dashboard renders 8 architecture rows and 25 queue rows with no page
errors. Genuine ChatGPT connector connectivity is not claimed. No push/merge/deploy;
local checkpoint commits/tags are created with this checkpoint.

Phase 7 — Research Dashboard: actual experiment results with baseline comparisons, hallucination
statistics, retrieval metrics, citation accuracy, latency, failed examples, experiment history,
JSON/CSV exports. No fabricated statistics.

Phase 8 — ChatGPT MCP Integration: read-only repository-scoped MCP tools
(search_repository, inspect_symbol, get_file_context, retrieve_evidence,
get_repository_relationships, verify_code_claim) with access controls, scope validation,
output limits, local-only until secure connection approved, reuse existing SQLite index.

Phase 9 final verification: full backend suite 241 passed after adding MCP path-traversal coverage for `../README.md` and `/etc/passwd`; frontend 27/27 Vitest, clean oxlint, and a 2914-module production build (main 247.83 kB / 77.34 kB gzip, lazy graph 463.71 kB / 116.91 kB gzip, CodeViewer 124.11 kB / 41.92 kB gzip). Browser acceptance captured 64 screenshots across 12 views at desktop/light-dark, 10 views at tablet/mobile light-dark; no console errors and no horizontal overflow at 1440/820/390 px. Interaction checks passed 25/25, including theme toggle, graph controls/search, MCP status/tools, review save/CSV/cleanup back to 900 pending/0 reviewed, keyword search, an Assistant grounded answer with source evidence, Activity/Settings, mobile menu/Escape/navigation, and skip-link focus. Responsive fixes for research grids/tables and a Sigma zero-width guard/resize observer/unmount cleanup removed the prior transient graph errors. Final dashboard is 900/900 with 0 error rows; the review DB is empty after the smoke; live DB SHA256 remains `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`; architecture comparison was regenerated for 8 architecture values (llm_only has 200 rows) with automated unsupported/not-contradicted rates. No push/merge/deploy; no held-out answers or human labels were fabricated or modified. Release candidate v1.0.0-rc.1 scope, verification, rollback, and known limitations are documented in `docs/RELEASE_NOTES.md`; MCP remains disabled by default, the frozen database is not committed, and the candidate is local-only.

Phase 9 — Final Verification: full backend/frontend test suites, browser acceptance testing,
verify debugging/refactoring/test-generation, audit secrets/dependencies/cloud config/data
disclosure/adaptive retry limits, update docs, local checkpoints after each phase.

### Phase 9.1 — Release consistency and provider reliability

- Corrected stale package docs and release/architecture/README/progress statements. Added a current capability classification separating implemented, provider-dependent, disabled-by-default, experimental, mock-tested, and unimplemented features; annotated historical Day 5–8/Day 13–14 “future work” wording as milestone-specific.
- Fixed adaptive RAG provider selection: explicit providers are resolved and checked against their own configuration/availability; unavailable explicit providers fail without fallback. `/rag/query` maps invalid selections to 422 and unavailable selections to 409.
- Enforced `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA` in availability, single/batch generation, and indexing; remote embedding providers are rejected before HTTP when enabled. Local Nomic remains available; default remains enabled.
- Added regression tests for explicit provider selection, default-none overrides, unavailable/invalid providers, partial provider comparison, and locked/unlocked embedding privacy, plus API 422/409 mappings.
- Preserved all 900 experiment rows, 3,518 claims, splits, frozen DB/SHA256, original benchmark outputs, and review records; the expensive benchmark was not rerun. Full backend suite: 256 passed. New targeted provider/embedding/API tests: 15 passed. Frontend: 27/27 Vitest, clean lint, and a 2914-module `tsc -b` + production build. Frozen/live DB SHA256 remains `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1` after restoring the live DB from frozen; review DB has 0 smoke rows; research result hashes were unchanged.

### Post-a41c240 / Phase 9.2 — readiness, runtime, and MCP verification

- Merged `origin/main` (`70431ef`, including `31a7ad7`) locally and reconciled `render.yaml`/`docs/DEPLOYMENT.md` to the upstream `-jqs7` Render hostnames. No push/deploy.
- Added `/ready` SQLite/schema readiness, kept `/health` liveness, added `/ready` to public paths, and set Render `healthCheckPath: /ready`. Pinned Render Python 3.13.15 and made `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` explicit. Added health/readiness/config tests and a test-only rate-limit isolation fixture.
- Full backend suite: 260 passed; new health/readiness/config tests: 4. Frontend: 27/27, clean lint, 2914-module build. Frozen/live DB SHA256 remains `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`; review DB 0 rows; queue/dashboard 900/0 and 900/900/0; MCP disabled, port 8765 free.
- MCP: actual stdio server/eight tools are covered by regression tests. No ChatGPT plugin manifest, tunnel configuration/credential, tunnel process, or OAuth/resource-server setup was present in the repo/local environment; genuine ChatGPT discovery/queries remain an external blocker. No public tunnel/Ollama exposure.
- Preserved research results/hashes/splits/tags/privacy; benchmark not rerun. No push/deploy/publish.

### Final deployment preparation (from 63712ef)

- Replaced unsupported `pythonVersion` with Render `PYTHON_VERSION=3.13.15`; validated `render.yaml` against the official schema with 0 errors. Preserved `-jqs7` hostnames and read-only/AI-disabled/no-public-MCP-or-Ollama configuration.
- Kept `/health` liveness and `/ready` SQLite/schema readiness; Render uses `/ready`. Updated tests for `PYTHON_VERSION`, no `pythonVersion`, hostnames, AI/lock/MCP/Ollama exclusions, and readiness.
- Full backend: 260 passed. Frontend: 27/27, clean lint, 2914-module build. Production old commit 70431ef: `/health` 200, `/ready` 401 (new route not live), `/repositories` 401, CORS/trusted-host behavior correct, provider/MCP endpoints 401 anonymous. No push/merge/deploy/publish/tag move; benchmark not rerun.
- Prepared `docs/RELEASE_PR.md` with PR details and post-deploy verification/rollback checklist. Preserved frozen/live DB hashes, 900/900 results, 3,518 claims, review records, and tags. Genuine ChatGPT plugin/tunnel/OAuth verification remains blocked by missing external access.

Constraints: no paid API calls, no large model downloads, Ollama default, no mandatory new DB,
no cloud transmission of private source, no SprintForge modifications, no push/merge/deployment,
no fabricated results. Blocked phases are documented and independent tasks proceed.

### Day 19 — deployment and authentication foundation

- Added opt-in local bearer-token authentication and loopback-bound local Compose services.
- This milestone was extended by the Render implementation below; local Compose and Qdrant remain optional.

### Day 20 — Render deployment hardening (configured, not deployed)

- Configured the Render Blueprint for free static hosting and a free native Python API with ephemeral storage; SQLite and bare repositories are not persistent on this tier.
- Added `/api` production routing, an exact HTTPS CORS origin and trusted-host allowlist, secure HttpOnly session cookies, production startup validation, and public root/health routes only.
- Added bounded request bodies, in-memory request/AI/login/import rate limits, repository size/count/file caps, embedding chunk caps, and provider/import timeouts.
- Kept provider credentials out of the frontend; hosted OpenAI-compatible providers remain disabled until manually configured. Docker sandbox execution and Qdrant remain optional.
- Added exact setup/cost/free-tier documentation in [DEPLOYMENT.md](./DEPLOYMENT.md). No Render service, paid provider, local-machine exposure, or deployment was created.
- Full local backend/frontend checks and GitHub Actions on the retrieval branch passed; the deployment has not been applied or live-verified.
