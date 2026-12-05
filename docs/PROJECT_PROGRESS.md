# Project progress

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

## Not started

Days 5–14 remain future work: semantic search, grounded AI assistance, debugging/refactoring/test workflows, orchestration, safe execution, evaluation, final integration, and production readiness. Do not describe those capabilities as implemented until verified.
