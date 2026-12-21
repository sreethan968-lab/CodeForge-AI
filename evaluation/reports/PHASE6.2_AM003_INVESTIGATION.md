# am-003 Investigation: Open-Ended Structure Question

## Dataset entry

- **ID:** `am-003`
- **Repo:** fastapi
- **Category:** ambiguous
- **Difficulty:** medium
- **Question:** "What is the recommended way to structure a large FastAPI application with multiple routers?"
- **Expected answer:** "This is somewhat open; a valid answer describes using APIRouter instances, including them in the FastAPI app, and organizing by feature/domain."
- **Relevant files:** `[]` (empty)
- **Evidence note:** "No single canonical snippet; APIRouter composition is the general approach."
- **Expected abstention:** false

## Full-run rows

| Suite | Config | Citations | Evidence status | Claims (supported/unsupported) | Recall | Missing/blocking | Answer chars |
|---|---|---|---:|---|---:|---:|---:|
| benchmark | `adaptive_hybrid_verified` | 8 | sufficient | 6 (5/1) | 0.000 | 0 / 0 | 797 |
| ablations | `full_adaptive_verified` | 8 | sufficient (nested assessment) | 5 (5/0) | 0.000 | 0 / 0 | 621 |

Both rows answered rather than abstained. The adaptive row has one non-blocking insufficient claim; the full_adaptive row has all 5 claims supported. Neither has missing or blocking entities.

## Source evidence

The adaptive/full_adaptive rows retrieve these actual indexed sources:

1. `docs/en/docs/tutorial/bigger-applications.md` (lines 1-40)
   - Documents the "Bigger Applications - Multiple Files" structure: `app/main.py`, `app/dependencies.py`, `app/routers/{items,users}.py`, `app/internal/admin.py`, and `__init__.py` files.
   - Shows including routers with `app.include_router(...)`.
2. `fastapi/routing.py` (lines 2465-2504)
   - Contains the `APIRoute` docstring/reference material for route definitions.
3. `fastapi/applications.py` (lines 1697-1736)
   - Contains `include_router` documentation/example material.
4. `docs_src/bigger_applications/app/main.py` (lines 1-23)
   - Imports `dependencies`, `internal.admin`, and `routers.items/users`, then calls `app.include_router(users.router)`, `app.include_router(items.router)`, and `app.include_router(admin.router, ...)`.

The answers describe exactly these mechanisms: multiple router modules, `APIRouter`, inclusion with `include_router`, and organization by feature/domain (`routers`, `internal`). The cited source content supports the substantive answer.

## Conclusion

The 0.0 recall is a reference/metric gap, not a retrieval or abstention failure:

- The dataset entry has no `relevant_files` and an open expected answer, so the recall scorer has no reference paths/symbols to match.
- The rows retrieved the correct documentation and source example, answered the question, and have sufficient evidence with no missing/blocking entities.
- `full_adaptive_verified` has 5/5 supported claims; `adaptive_hybrid_verified` has 5 supported and 1 non-blocking insufficient claim.
- The separate bare-`__init__.py` basename rule is a verifier behavior for ambiguous paths; it is not the cause of `am-003` recall 0.0.

No held-out answer was modified. `am-003` is a development item; no dataset entry, row, or result was changed for this investigation. The finding is recorded in the final report's known-issue section and this note.