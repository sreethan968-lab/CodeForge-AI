# Phase 7 Dashboard/Graph Browser Verification

- Browser: Chromium (Playwright) headless, 1440x1000
- Views verified: Research dashboard (full running experiment, pilot, Phase 6.1 preliminary), question drawer, light/dark theme, pause/resume controls, repository intelligence map, and the Phase 6.3 Research validation view.
- Pause/resume verified through the dashboard controls and the full experiment status.
- Page errors: none
- Full experiment status at check: {"state":"running","completed_pairs":71,"expected_pairs":900,"eta_seconds":18144.2,"complete":false,"final_state":"running"}
- Pause flag removed after the check so the background runner resumes.

## Final complete-dashboard check (after backend restart and database restore)

- Backend `/evaluation/dashboard?experiment=phase6.2`: complete, 900/900, 0 errors, 20 held-out question IDs, split counts 80 development / 20 held-out, 9 suite/config pairs, frozen index ok, no pause.
- Frontend: 900/900 pairs, complete, 20 held-out questions / 180 held-out rows, 8 config names / 9 suite/config pairs, 500 rows loaded (table display cap; aggregates cover all 900), no page errors.
- Live `workspace/codeforge.db` SHA256 `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`, matching the pre-test backup and frozen DB.
- Screenshots: 01-11 from the running/pause/graph verification; `12-final-complete-dashboard.png` from the final complete check; `13-phase63-validation.png` from the Phase 6.3 check.

## Phase 6.3 Research validation browser check

- Browser: Chromium (Playwright) headless, 1440x1000.
- View verified: Research validation (saved-answer claim verification, dataset quality, performance, paired statistics, and human review queue).
- Queue rows rendered in the first page: 25; summary/quality/statistical sections present: yes; pending-review context present: yes.
- Page errors: none.
- Screenshot: `13-phase63-validation.png`.

## Phase 7.1 Human review and API verification

- Direct `/api/evaluation/experiments` returns 200 in development and production simulation with the owner token; `/evaluation/experiments` also returns 200; production without a token returns 401; the Vite `/api` proxy returns 200.
- Graph persistence: 32 graph/refresh tests pass, including same-revision cache reuse, cache invalidation after refresh, and a post-refresh rebuild with added/removed files.
- Human review: 6 API tests pass (pending/CSV without an invented rubric, valid update, invalid rubric/missing reviewer, unknown/duplicate key rejection, persistence across clients, upsert). The real UI saved `cu-001 / llm_only` as `correct`, reload showed reviewed/correct, the CSV contained 900 rows with one reviewed and pending rows empty, and cleanup restored 900 pending. Screenshots: `14-phase63-review-ui-reviewed.png`, `15-phase63-review-ui-pending.png`.
- Architecture-specific Phase 6.3 results were generated from the same fresh verification pass for all 900 rows; 8 unique architectures appear (llm_only has 200 rows across both suites). These are automated claim rates, not human correctness.

## Phase 8 MCP verification

- Six MCP tests pass: disabled by default, HTTP token-required startup, remote binding without `ALLOW_REMOTE`, eight stdio tools with allowlist/secret/redaction/Ollama explain, and Streamable HTTP 401 plus authorized client. No genuine ChatGPT connector connectivity was tested.

## Final suite and dashboard check

- Full backend suite: 238 passed after the Phase 7.1/8 changes (including graph/refresh, review API, API-prefix middleware, and six MCP tests).
- Frontend: 22/22 Vitest tests, clean oxlint, production build passed.
- Dashboard check: Architecture-specific claim verification renders 8 architecture rows; the review queue first page renders 25 rows; no page errors. Screenshot: `16-phase63-architecture-comparison.png`.
- Live `workspace/codeforge.db` restored from the frozen snapshot with SHA256 `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`; `/api/evaluation/experiments` and `/evaluation/experiments` return 200 in development, and production returns 200 with the owner token / 401 without it.

## Phase 9 final verification

- Full backend suite: 241 passed after the MCP path-traversal tests (`../README.md`, `/etc/passwd`) and graph/review/MCP changes.
- Frontend: 27/27 Vitest tests, clean oxlint, production build passed (2914 modules). Final main bundle 247.83 kB / 77.34 kB gzip; lazy graph chunk 463.71 kB / 116.91 kB gzip; CodeViewer 124.11 kB / 41.92 kB gzip; CSS 28.88 kB / 6.14 kB gzip plus research CSS 11.74 kB / 2.71 kB gzip.
- Browser acceptance: 64 screenshots in `docs/screenshots/phase9` (12 views desktop light/dark, 10 views tablet/mobile light/dark) plus 7 interaction captures (71 total). `console-issues.txt` is empty; all captured pages have no horizontal overflow at 1440, 820, or 390 px. Captures are non-blank (23.8–861.2 KB).
- Interaction acceptance: 25/25 checks pass. Verified theme toggle, graph zoom/fit/search/controls, MCP status/tools, review save + CSV export + cleanup to 900 pending/0 reviewed, keyword search result, Assistant grounded answer with source evidence, Activity/Settings, mobile menu/Escape/navigation, and skip-link focus.
- Responsive fixes: the research analytics/validation grids and confusion/queue tables now stay within the viewport; the graph container has a zero-width guard/resize observer and Sigma cleanup on unmount, eliminating the previous transient “Container has no width” errors.
- Final API checks: dashboard 900/900 with 0 error rows; review queue 900 pending/0 reviewed after cleanup; `/mcp/config` disabled; `/api/evaluation/experiments` 200; live database SHA256 `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`; review DB 0 rows after the smoke cleanup.
- Architecture comparison regenerated for all 900 rows: 8 architecture values (llm_only has 200 rows across both suites), with unsupported/not-contradicted rates and suite/config/split detail. This is automated claim verification, not human answer correctness.
- Screenshot sensitivity review: all 98 PNGs were checked for embedded text metadata (none); final Phase 9 rendered page/assistant/search text was scanned for credentials, bearer tokens, API keys, local user paths, and email addresses (no findings). The synthetic validation-decision capture was removed and replaced by a post-cleanup 900-pending capture. Test-only fake keys/tokens are labeled synthetic; README/docs MCP token values are placeholders. `.pytest_cache` and other generated caches are ignored; the review DB is separate and empty.
- No push, merge, or deploy was performed. No held-out answers or human labels were fabricated or modified. Release candidate scope, rollback, and known limitations are in `docs/RELEASE_NOTES.md`.
