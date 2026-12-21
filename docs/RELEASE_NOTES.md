# CodeForge AI — Release Candidate v1.0.0-rc.1

Date: 2026-12-20
Status: local release candidate; not pushed, merged, deployed, or publicly exposed.
Checkpoint commit: `feat(release): CodeForge AI research release candidate`
Tag: `v1.0.0-rc.1`

## Scope

This checkpoint closes Phase 9 local verification and hardening without introducing new product features. It preserves the Phase 1–6.3 research results and evidence, adds the Phase 9 MCP configuration/status surface, graph cache/deduplication, responsive/accessibility fixes, and final release documentation.

Included:

- MCP read-only `/mcp/config` status endpoint and frontend MCP configuration page; the MCP server remains disabled by default and is not managed by the app.
- Repository graph persistence with revision-aware caching, duplicate-edge deduplication, layout/render metrics, and unmount cleanup.
- Phase 6.3 review queue/decision API and UI, CSV export, validation/cleanup smoke, and research dashboards.
- Light/dark theming, skip link, lazy view/code-viewer splitting, graph controls/error boundary, responsive research grids/tables, and reduced-motion support.
- Updated tests, acceptance harnesses, release notes, and verification evidence.

## Verification evidence

- Backend: 241 passed.
- Frontend: 27/27 Vitest passed; oxlint clean; production build passed with 2914 modules.
- Main bundle: 247.83 kB / 77.34 kB gzip. Lazy graph chunk: 463.71 kB / 116.91 kB gzip. CodeViewer: 124.11 kB / 41.92 kB gzip. App CSS: 28.88 kB / 6.14 kB gzip; research CSS: 11.74 kB / 2.71 kB gzip.
- Browser acceptance: 64 captures (12 desktop views, 10 tablet/mobile views) across light/dark, plus 7 interaction captures (71 images total). No console errors and no horizontal overflow at 1440, 820, or 390 px. 25/25 interaction checks passed.
- Screenshot review: 98 PNGs checked for embedded text metadata (none); final Phase 9 rendered text was scanned for credentials, bearer tokens, API keys, private paths, and email addresses (no findings). The synthetic validation-decision capture was removed; the interaction harness now captures the post-cleanup 900-pending queue. Test-only fake keys/tokens in `tests/test_mcp_server.py` are labeled synthetic; README/docs MCP token values are placeholders.
- Dashboard: 900/900 pairs, 0 error rows. Review queue after smoke: 900 pending, 0 reviewed. Review DB has no smoke rows.
- Live `workspace/codeforge.db` restored from `workspace/codeforge_phase6.1_frozen.db`; frozen and live SHA256: `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`.
- MCP: `/mcp/config` reports `enabled: false`, `transport: stdio`, no remote/allowlist, 8 read-only tools, no secrets; no MCP listener is started by the app.
- Research: Phase 6.2 remains 900/900 pairs across 100 questions (80 development / 20 held-out per configuration), with 14 expected abstentions and no modified held-out answers. Phase 6.3 has 900 saved answers / 3,518 claims; 2,430 supported, 179 contradicted, 909 insufficient, and 165 no-claim rows; the architecture comparison covers 8 architecture values (`llm_only` has 200 rows). These are automated claim-verification results, not human answer correctness.
- No held-out answers or human labels were fabricated or modified. The review smoke used a synthetic reviewer name and was cleaned from `evaluation/reviews/reviews.db`.

## Phase 9.1 — Release consistency and provider reliability

`v1.0.0-rc.1` remains unchanged. This section documents the subsequent local Phase 9.1 checkpoint commit.

- Corrected `app/rag/__init__.py`, `app/agents/__init__.py`, `README.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_PROGRESS.md`, and this release note. Outdated Day 5–8/Day 13–14 “future work” wording is annotated as historical; a current capability classification separates implemented, provider-dependent, disabled-by-default, experimental, mock-tested, and unimplemented features.
- Fixed the adaptive RAG provider gate: explicit providers are resolved and checked against their own configuration/availability before synthesis; unavailable explicit providers raise a clear error and never silently fall back. `/rag/query` returns 422 for invalid provider selections and 409 for unavailable selected providers.
- Enforced `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA` in availability checks, generation, batching, and indexing. When enabled, remote OpenAI/OpenAI-compatible embedding requests are rejected before HTTP; local Nomic remains available. Default remains enabled.
- Added regression coverage for Ollama-available/OpenAI-disabled, OpenAI-configured/Ollama-unavailable, default-none with explicit override, both-unavailable, invalid provider, partial provider comparison, and locked/unlocked embedding behavior.
- Preserved all 900 Phase 6.2 experiment rows, all 3,518 verified claims, the 80/20 development/held-out splits, frozen DB/SHA256, original benchmark outputs, and human review records. The expensive benchmark was not rerun.
- Targeted provider/embedding/API regression tests: 15 passed. Full backend suite: 256 passed. Frontend: 27/27 Vitest, oxlint clean, and a 2914-module production build with `tsc -b` type-checking. No benchmark rerun.

## Post-a41c240 / Phase 9.2 — readiness, runtime, and MCP verification

- Merged `origin/main` (`70431ef`, including `31a7ad7`) locally and reconciled `render.yaml`/`docs/DEPLOYMENT.md` to the upstream `-jqs7` Render hostnames. No push or deploy.
- Added `/ready` with SQLite/schema readiness, kept `/health` as liveness, added `/ready` to public paths, and changed Render `healthCheckPath` to `/ready`.
- Pinned Render Python 3.13.15 and made `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` explicit. Added tests for `/health`, `/ready` 200/503, missing schema, and Render runtime/privacy defaults.
- Added a test-only rate-limit isolation fixture so the complete backend suite is deterministic. Final full suite: 260 passed; new health/readiness/config tests: 4. Frontend: 27/27, lint clean, 2914-module build.
- MCP: the actual stdio MCP server and its eight read-only tools are covered by the MCP regression suite. No ChatGPT plugin manifest, tunnel configuration/credential, tunnel process, or OAuth/resource-server setup was present in the repository or local environment; genuine ChatGPT plugin discovery/queries remain an external blocker. No public tunnel/Ollama exposure was created.
- Preserved research results, hashes, splits, tags, and privacy controls; benchmark not rerun.

## Final deployment preparation (from 63712ef)

- Replaced unsupported `pythonVersion: 3.13` with Render `PYTHON_VERSION=3.13.15`; validated `render.yaml` against the official schema `https://render.com/schema/render.yaml.json` with 0 errors.
- Preserved confirmed `-jqs7` production hostnames and the read-only/AI-disabled/no-public-MCP-or-Ollama configuration. Kept `/health` liveness and `/ready` SQLite/schema readiness; Render uses `/ready`.
- Added `tests/test_health_readiness.py` render assertions for `PYTHON_VERSION`, no `pythonVersion`, hostnames, AI/lock/MCP/Ollama exclusions, and readiness. Full backend: 260 passed. Frontend: 27/27, lint clean, 2914-module build.
- Prepared `docs/RELEASE_PR.md` with PR details and the post-deploy verification/rollback checklist. No push, merge, deploy, publish, tag move, benchmark rerun, or paid API call.
- Production currently remains `70431ef`: `/health` 200, `/ready` 401 (new public route not live), anonymous `/repositories` 401, CORS/trusted-host behavior correct, provider/MCP endpoints 401 anonymous. Recheck `/ready` and provider/MCP exposure after approved deploy.
- Preserved frozen/live DB SHA256, 900/900 results, 3,518 claim evaluations, review records, and existing tags. Genuine ChatGPT plugin/tunnel/OAuth verification remains blocked by missing external access.

## Known limitations

- Local candidate only: no public endpoint, OAuth/HTTPS production deployment, cloud persistence, or managed MCP server. MCP is disabled by default and remains read-only; remote HTTP requires explicit opt-in, loopback defaults, and bearer-token configuration.
- SQLite local storage; the research/frozen database is not committed. Database files and imported repository workspaces are ignored by Git.
- Implemented: lexical + embedding retrieval (SQLite, optional Qdrant), Nomic/OpenAI-compatible embeddings, LangGraph hybrid/adaptive RAG with deterministic claim verification, local Ollama and optional/disabled OpenAI, Tree-sitter for Python/JS/TS, static revision-cached repository graphs, review-only LangGraph workflow plans/drafts/approvals, and a separate default-disabled eight-tool read-only MCP server.
- Provider-dependent: Ollama, OpenAI/OpenAI-compatible chat/embeddings, and Qdrant require explicit configuration/availability. Explicit RAG providers are validated against their own availability; unavailable explicit providers fail instead of falling back, and paid providers are never selected implicitly. `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` (default) rejects remote embedding providers before HTTP.
- Disabled by default: cloud/OpenAI LLM use, remote embeddings under the lock, the separate MCP server, live Qdrant operation, and Docker sandbox execution.
- Experimental: hybrid/adaptive RAG, embeddings/retrieval, claim verification, workflow drafts, graph metrics, and Phase 6.2/6.3 analyses are local evaluations/comparisons, not production-accuracy claims. Provider/OpenAI HTTP boundaries are mock-tested; live local behavior is integration/evaluation evidence.
- Unimplemented/default: autonomous tool use, code execution, sandboxing, patch/test execution, background/multi-agent orchestration, a general LLM hallucination scorer, a required external vector database, default cloud OpenAI, public deployment/OAuth/ChatGPT connector, and a broad new evaluation harness beyond the existing Phase 6.2/6.3 scripts.
- Genuine ChatGPT plugin discovery/OAuth 2.1/resource-server integration and tunnel connectivity were not available or verified. The actual stdio MCP server and eight read-only tools are covered by regression tests, but a ChatGPT connector/tunnel was not connected and no genuine ChatGPT repository query was performed. No public tunnel/Ollama exposure was created.
- The final checkpoint is local; production remains `70431ef`, and `/ready` returns 401 there until the new public route is deployed. The official schema validation passes with 0 errors, but deployment/auto-deploy has not been run. No new tag was created.
- Git history scan (79 commits) found 11 redacted matches: 9 historical synthetic/test-fixture and local-path matches (synthetic test key/token fixtures, fake `C:/Users/example/project` test paths, and a historical local-user path in old `PHASE6.2_FINDINGS_SUMMARY.md` commits), plus 2 self-references to the fake example path in this release note. The current tree is redacted; no rewrite/tag move was performed. No `.env`/DB/workspace tracked objects were found.
- Render live commit, service branch, hostname, and deployment were not verified; the local merge reconciles the upstream `-jqs7` config. `PYTHON_VERSION=3.13.15` and `/ready` are pinned/configured in the Blueprint, but no deployment was run.
- `/health` is liveness only; `/ready` checks SQLite/schema readiness, not optional LLM/Qdrant/provider availability. Disabled/optional dependencies may be unavailable while `/ready` remains ready.
- Sandbox execution and automatic patch/test execution are intentionally absent; human approval changes workflow state only and never executes or applies content.
- Ollama token usage is not reported (returns zero), so cost/token metrics are unavailable; latency and context size are used instead. Paid OpenAI providers are not configured for the default path.
- Benchmark n=100 with 80 development / 20 held-out per configuration; no human significance testing or human label validation. Some rows have no extractable claims, ambiguous basename matches, or empty reference metadata; those are documented as limitations, not hidden.
- `am-001` has a genuine wrong-evidence path for the middleware snippet, and `am-003` has a metric/reference gap from empty `relevant_files`/open expected answer; neither is treated as a retrieval/answer success.
- Performance numbers are local hardware measurements with a pure-Python NumPy fallback in the current environment; they are not production SLA figures.
- Screenshots passed automated console/overflow/non-blank/metadata checks; a human visual design sign-off is still recommended.
- The dashboard warm cache is generated and ignored by Git; the underlying results remain in the tracked JSONL/JSON/report artifacts.

## Rollback / preservation

The checkpoint is local and reversible via the tag/commit. If a full backend test run modifies the live database, restore it from `workspace/codeforge_phase6.1_frozen.db` and verify the SHA256 above. Do not restore over a database containing new research unless that new work is deliberately preserved. Keep the review DB separate from the frozen research index. Do not push, merge, deploy, or expose the local candidate without a separate security/deployment review.