# GitHub PR and deployment checklist — final preparation

## PR details

- **Base:** `main` (`70431ef` at the start of this task; production currently runs `70431ef`)
- **Head:** `feature/research-upgrade` (final local checkpoint after this work)
- **Title:** `feat(release): final deployment preparation — PYTHON_VERSION, readiness, and verification`
- **Labels:** `release`, `deploy-prep`, `render`
- **Review focus:**
  - Replace unsupported `pythonVersion` with `PYTHON_VERSION=3.13.15`.
  - Preserve confirmed `-jqs7` hostnames and read-only public behavior.
  - Keep AI providers disabled, no public MCP/Ollama, and explicit local-embedding lock.
  - Verify schema validation, tests/build, secrets scan, and hash/tag preservation.

## Summary

- Replaced `pythonVersion: 3.13` with `PYTHON_VERSION=3.13.15` in the Render API environment.
- Validated `render.yaml` against the official schema `https://render.com/schema/render.yaml.json` with **0 errors**.
- Preserved `codeforge-ai-api-jqs7.onrender.com` and `codeforge-ai-demo-jqs7.onrender.com`.
- Added/kept `/health` liveness and `/ready` SQLite/schema readiness; Render uses `/ready`.
- Confirmed the local-embedding lock and disabled LLM/embedding/Qdrant/MCP/Ollama configuration.
- Merged upstream Render fixes locally (`70431ef`/`31a7ad7`) and reconciled hostnames.
- Full backend 260 passed; frontend 27/27, lint clean, 2914-module build; no benchmark rerun.

## Current production observations (pre-merge, commit 70431ef)

- `/health` → 200 `{"status":"ok"}`.
- `/ready` → 401 on the old deployment because `/ready`/public routing is in the new checkpoint; expected 200 after deploy.
- `/repositories` → 401 anonymous.
- CORS allowed demo origin; untrusted origin gets no `Access-Control-Allow-Origin`.
- Unknown `Host` → 403; allowed hostname → 200.
- `/providers/status`, `/api/mcp/config`, and `/mcp` → 401 anonymous; no public provider/MCP exposure observed.
- `/health` is liveness; `/ready` is the new readiness check.

## Deployment verification checklist (after approved merge/deploy)

1. Confirm Render auto-deploy from `main` runs the new merge commit on both services; confirm no rollback to `70431ef`.
2. `GET /health` → 200 `{"status":"ok"}`.
3. `GET /ready` → 200 `{"status":"ready","database":"ok"}`. If still 401, verify public routing/`/ready` in the deployed commit and roll back if needed.
4. `GET /repositories` anonymous → 401; authenticated session still works.
5. CORS with the demo origin → allowed; untrusted origin → not allowed.
6. Unknown Host → rejected; allowed API Host → 200.
7. Authenticated `/providers/status` → `LLM_PROVIDER=none`, `EMBEDDING_PROVIDER=none`, OpenAI not configured; no paid provider.
8. `/api/mcp/config` and `/mcp` → no public MCP access (401/404 as appropriate); no MCP/Ollama public listener.
9. Frontend loads and calls the API base URL; anonymous demo remains read-only; no new paid calls or benchmark rerun.
10. Re-run secrets scan and verify frozen/research hashes/tags unchanged.

## Secrets and history scan

- Working tree/staged files: no real credentials, `.env`, DB, workspace, `node_modules`, or `dist` artifacts. Final checkpoint: 7 files, 86 insertions, 5 deletions; no forbidden paths.
- Git history (79 commits): 11 redacted matches — 9 historical synthetic/test-fixture and local-path matches (synthetic OpenAI key/token in `tests/test_mcp_server.py`, fake `C:/Users/example/project` paths in `tests/test_repository.py`, and a historical local-user path in old `PHASE6.2_FINDINGS_SUMMARY.md` commits), plus 2 self-references to the fake example path in this PR documentation. The current findings summary is redacted; no rewrite or tag move was performed.
- No `.env`, database, workspace, `node_modules`, or `dist` objects are tracked in history. No real production credential was found.

## Rollback

If `/ready` fails or production auth/CORS/trusted-host behavior regresses, roll back to `70431ef` through Render/GitHub after approval. Preserve the local checkpoint and frozen DB; do not restore research DBs over newer data without review.