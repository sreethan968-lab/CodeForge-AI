# Phase 9 browser acceptance harness

These are temporary, repository-root-relative Playwright acceptance harnesses. They are not application dependencies and are not run by the frontend build.

Run from the repository root's `frontend` directory with the production preview on `127.0.0.1:4173` and the backend on `127.0.0.1:8000`:

```powershell
cd frontend
node ../docs/phase9-acceptance/acceptance.mjs
node ../docs/phase9-acceptance/interactions.mjs
```

Playwright is a temporary acceptance tool, not an application dependency: it was installed with `npm install --no-save playwright@1.66.1` in `frontend`. The harnesses resolve that local install from `frontend/node_modules`.

`acceptance.mjs` captures 64 screenshots across all 12 views at desktop/light and dark, plus 10 views at tablet/light and dark and mobile/light and dark. It records console errors and horizontal-overflow checks in `docs/screenshots/phase9/console-issues.txt`.

`interactions.mjs` exercises the theme toggle, graph controls/search, MCP status, the human-review save/CSV/cleanup cycle, keyword search, an Assistant answer with source evidence, Activity/Settings, the mobile menu/Escape/navigation, and the skip link. It writes `docs/screenshots/phase9/interaction-issues.txt`.

The review-decision smoke uses reviewer name `Phase 9 Acceptance`, saves one decision, exports a CSV to the temporary directory, deletes the test row from `evaluation/reviews/reviews.db`, refreshes, and verifies the queue is back to 900 pending rows. It captures the post-cleanup queue, not the synthetic decision. The temporary CSV is outside the repository.

Final results: 64 acceptance captures plus 7 interaction screenshots (71 total), no console errors, no horizontal overflow, 25/25 interaction checks, and the review queue restored to 900 pending / 0 reviewed. The screenshots are non-blank (23.8–861.2 KB each). Final rendered text and PNG metadata were scanned for credentials, tokens, private paths, and email addresses with no findings. Visual review is still recommended for design sign-off; automated checks cover console health, responsive overflow, and the stated interactions.