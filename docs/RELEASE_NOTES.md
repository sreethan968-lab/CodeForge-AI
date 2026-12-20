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

## Known limitations

- Local candidate only: no public endpoint, OAuth/HTTPS production deployment, cloud persistence, or managed MCP server. MCP is disabled by default and remains read-only; remote HTTP requires explicit opt-in, loopback defaults, and bearer-token configuration.
- SQLite local storage; the research/frozen database is not committed. Database files and imported repository workspaces are ignored by Git.
- No semantic search, vector database, embeddings service, LLM client, agent runtime, sandbox execution, human-approval workflow, or evaluation harness beyond the existing Phase 6.2/6.3 scripts. These remain future work.
- Ollama token usage is not reported (returns zero), so cost/token metrics are unavailable; latency and context size are used instead. Paid OpenAI providers are not configured for the default path.
- Benchmark n=100 with 80 development / 20 held-out per configuration; no human significance testing or human label validation. Some rows have no extractable claims, ambiguous basename matches, or empty reference metadata; those are documented as limitations, not hidden.
- `am-001` has a genuine wrong-evidence path for the middleware snippet, and `am-003` has a metric/reference gap from empty `relevant_files`/open expected answer; neither is treated as a retrieval/answer success.
- Performance numbers are local hardware measurements with a pure-Python NumPy fallback in the current environment; they are not production SLA figures.
- Screenshots passed automated console/overflow/non-blank/metadata checks; a human visual design sign-off is still recommended.
- The dashboard warm cache is generated and ignored by Git; the underlying results remain in the tracked JSONL/JSON/report artifacts.

## Rollback / preservation

The checkpoint is local and reversible via the tag/commit. If a full backend test run modifies the live database, restore it from `workspace/codeforge_phase6.1_frozen.db` and verify the SHA256 above. Do not restore over a database containing new research unless that new work is deliberately preserved. Keep the review DB separate from the frozen research index. Do not push, merge, deploy, or expose the local candidate without a separate security/deployment review.