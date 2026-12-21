# Phase 6.3 Saved-Answer Claim Verification

- Source: Phase 6.2 full 900 rows (400 benchmark + 500 ablation).
- Verified rows: 735 / 900
- No claims extracted: 165
- Verification errors: 0
- No answer: 0
- Unknown repository: 0
- Claims: 3518
  - supported: 2430
  - contradicted / factual errors: 179
  - insufficient evidence: 909
  - unsupported aggregate (contradicted + insufficient): 1088
- Rows with no original Phase 6.2 claim counts: 564
- Original-vs-fresh claim-count disagreements (verified rows): 5
- Rows with original claims but fresh unavailable: 7
- Rows with original claims and a fresh disagreement: 5
- Elapsed: 0.001s

## By suite / config / split

| Suite | Config | Split | Rows | Verified | No claims | Errors | Claims | Supported | Contradicted | Insufficient | Unsupported aggregate | Original claims | Disagreements |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ablations | full_adaptive_verified | development | 80 | 66 | 14 | 0 | 497 | 406 | 0 | 91 | 91 | 570 | 3 |
| ablations | full_adaptive_verified | held_out | 20 | 20 | 0 | 0 | 138 | 119 | 0 | 19 | 19 | 138 | 0 |
| ablations | hybrid_no_verify | development | 80 | 66 | 14 | 0 | 322 | 201 | 14 | 107 | 121 | 0 | 0 |
| ablations | hybrid_no_verify | held_out | 20 | 17 | 3 | 0 | 59 | 43 | 3 | 13 | 16 | 0 | 0 |
| ablations | lexical_only | development | 80 | 61 | 19 | 0 | 146 | 106 | 1 | 39 | 40 | 0 | 0 |
| ablations | lexical_only | held_out | 20 | 18 | 2 | 0 | 45 | 30 | 3 | 12 | 15 | 0 | 0 |
| ablations | llm_only | development | 80 | 52 | 28 | 0 | 191 | 103 | 32 | 56 | 88 | 0 | 0 |
| ablations | llm_only | held_out | 20 | 17 | 3 | 0 | 62 | 33 | 8 | 21 | 29 | 0 | 0 |
| ablations | semantic_only | development | 80 | 70 | 10 | 0 | 310 | 184 | 24 | 102 | 126 | 0 | 0 |
| ablations | semantic_only | held_out | 20 | 18 | 2 | 0 | 63 | 36 | 1 | 26 | 27 | 0 | 0 |
| benchmark | adaptive_hybrid_verified | development | 80 | 67 | 13 | 0 | 482 | 409 | 0 | 73 | 73 | 532 | 2 |
| benchmark | adaptive_hybrid_verified | held_out | 20 | 20 | 0 | 0 | 141 | 126 | 0 | 15 | 15 | 141 | 0 |
| benchmark | hybrid_rag | development | 80 | 69 | 11 | 0 | 321 | 209 | 17 | 95 | 112 | 0 | 0 |
| benchmark | hybrid_rag | held_out | 20 | 19 | 1 | 0 | 67 | 46 | 4 | 17 | 21 | 0 | 0 |
| benchmark | llm_only | development | 80 | 56 | 24 | 0 | 212 | 111 | 37 | 64 | 101 | 0 | 0 |
| benchmark | llm_only | held_out | 20 | 16 | 4 | 0 | 81 | 38 | 12 | 31 | 43 | 0 | 0 |
| benchmark | semantic_rag | development | 80 | 66 | 14 | 0 | 296 | 182 | 20 | 94 | 114 | 0 | 0 |
| benchmark | semantic_rag | held_out | 20 | 17 | 3 | 0 | 85 | 48 | 3 | 34 | 37 | 0 | 0 |

## Interpretation

- `contradicted` is the factual-error class.
- `insufficient_evidence` means the pinned indexed source did not provide enough static evidence; it includes behavioral claims that cannot be proven statically.
- `unsupported_aggregate` is the umbrella non-supported count (contradicted + insufficient); it is not a fourth verifier class.
- `no_claims_extracted` and verification errors are unavailable measurements, not zero hallucination.
- Evidence includes the pinned object ID, path, line range, snippet, and match type from the indexed revision.

## Original-vs-fresh disagreements / unavailable

| Question | Config | Split | Status | Original total / supported / unsupported | Fresh total / supported / unsupported |
|---|---|---|---:|---:|---:|
| `cu-012` | `adaptive_hybrid_verified` | `development` | verified_disagreement | 7 / 6 / 1 | 1 / 1 / 0 |
| `mf-cf-002` | `adaptive_hybrid_verified` | `development` | no_claims_extracted | 17 / 12 / 5 | 0 / 0 / 0 |
| `mf-011` | `adaptive_hybrid_verified` | `development` | no_claims_extracted | 13 / 6 / 7 | 0 / 0 / 0 |
| `am-007` | `adaptive_hybrid_verified` | `development` | verified_disagreement | 9 / 5 / 4 | 2 / 2 / 0 |
| `cu-cf-007` | `adaptive_hybrid_verified` | `development` | no_claims_extracted | 8 / 6 / 2 | 0 / 0 / 0 |
| `da-003` | `full_adaptive_verified` | `development` | no_claims_extracted | 15 / 12 / 3 | 0 / 0 / 0 |
| `cu-012` | `full_adaptive_verified` | `development` | verified_disagreement | 7 / 6 / 1 | 1 / 1 / 0 |
| `mf-cf-002` | `full_adaptive_verified` | `development` | no_claims_extracted | 13 / 11 / 2 | 0 / 0 / 0 |
| `mf-008` | `full_adaptive_verified` | `development` | no_claims_extracted | 14 / 10 / 4 | 0 / 0 / 0 |
| `mf-009` | `full_adaptive_verified` | `development` | verified_disagreement | 11 / 6 / 5 | 2 / 2 / 0 |
| `am-007` | `full_adaptive_verified` | `development` | verified_disagreement | 9 / 5 / 4 | 2 / 2 / 0 |
| `cu-cf-007` | `full_adaptive_verified` | `development` | no_claims_extracted | 10 / 7 / 3 | 0 / 0 / 0 |

## Top contradictions

- `cu-004` / `llm_only` / `line_range`: [path:100] — File 'path' is not present in the indexed repository.
- `cu-004` / `llm_only` / `symbol`: It extends `Param` [path:100]. — Referenced path 'path' is not present in the indexed repository.
- `cu-005` / `llm_only` / `line_range`: [fastapi:10] — File 'fastapi' is not present in the indexed repository.
- `cu-005` / `semantic_rag` / `file_path`: [docs_src/handling_errors/tutorial005.py:1] — Referenced path '[docs_src/handling_errors/tutorial005.py:1]' is not present in the indexed repository snapshot.
- `cu-005` / `hybrid_rag` / `file_path`: [docs_src/handling_errors/tutorial005.py:1] — Referenced path '[docs_src/handling_errors/tutorial005.py:1]' is not present in the indexed repository snapshot.
- `cu-005` / `hybrid_rag` / `file_path`: /items/ — Referenced path '/items/' is not present in the indexed repository snapshot.
- `da-001` / `llm_only` / `snippet`: from fastapi._compat import ModelField, Undefined — Quoted snippet does not match source content in 'fastapi/routing.py'.
- `da-001` / `semantic_rag` / `snippet`: from fastapi._compat import ModelField, Undefined — Quoted snippet does not match source content in 'fastapi/routing.py'.
- `da-001` / `hybrid_rag` / `snippet`: from fastapi._compat import (
    ModelField,
    Undefined,
) — Quoted snippet does not match source content in 'fastapi/routing.py'.
- `da-002` / `llm_only` / `snippet`: from fastapi import BackgroundTasks — Quoted snippet does not match source content in 'fastapi/dependencies/utils.py'.
- `da-003` / `llm_only` / `file_path`: fastapi/security — Referenced path 'fastapi/security' is not present in the indexed repository snapshot.
- `da-004` / `semantic_rag` / `snippet`: import anyio — Quoted snippet does not match source content in 'docs_src/path_operation_advanced_configuration/tutorial002.py'.
- `db-003` / `llm_only` / `snippet`: from functools import cache

@cache
def expensive_computation():
    # This function performs an expensive computation
    pass — Quoted snippet does not match source content in 'fastapi/dependencies/utils.py'.
- `mf-002` / `llm_only` / `snippet`: # fastapi/security/oauth2.py:10
   class OAuth2PasswordBearer:
       def __init__(self, tokenUrl: str, scheme_name: str = None):
           self.tokenUrl = tokenUrl
           self.scheme_name = scheme_name or self.__class__.__name__ — Quoted snippet does not match source content in 'fastapi/security/oauth2.py'.
- `mf-002` / `llm_only` / `snippet`: # fastapi/security/oauth2.py:100
   @ Depends(OAuth2PasswordBearer(tokenUrl="token"))
   async def get_current_user(token: str = Depends()):
       # Token validation logic here
       return token — Quoted snippet does not match source content in 'fastapi/security/oauth2.py'.
- `mf-002` / `hybrid_rag` / `file_path`: /users/me — Referenced path '/users/me' is not present in the indexed repository snapshot.
- `mf-002` / `hybrid_rag` / `symbol`: - This instance is used as a dependency in the `get_current_user` function, which is applied to the `/users/me` endpoint using `Depends(oauth2_scheme)`. — Referenced path '/users/me' is not present in the indexed repository.
- `am-001` / `llm_only` / `import`: Here is how you can implement it:

```python
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime

app = FastAPI()

# Middleware to log request duration
@app.middleware("http")
async def log_r — Parsed module 'fastapi/responses.py' does not declare imported name 'JSONResponse
from datetime import datetime

app'.
- `am-001` / `semantic_rag` / `snippet`: app = FastAPI()
   app.add_middleware(add_process_time_header) — Quoted snippet does not match source content in 'docs_src/middleware/tutorial001.py'.
- `nx-002` / `llm_only` / `snippet`: # [fastapi/helpers.py:10]
def not_a_real_helper():
    return "I am not a real helper" — File 'fastapi/helpers.py' is not present in the indexed repository.

## Top insufficient evidence

- `cu-001` / `semantic_rag` / `symbol`: The `APIRoute` class in `fastapi/routing.py` is a subclass of `StarletteRoute` and is used to define routes for an API. — Symbol 'StarletteRoute' was not found in parsed file 'fastapi/routing.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `cu-001` / `hybrid_rag` / `symbol`: The `APIRoute` class in `fastapi/routing.py` is a subclass of `BaseRoute` and is used to define and handle HTTP routes in a FastAPI application. — Symbol 'BaseRoute' was not found in parsed file 'fastapi/routing.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `cu-001` / `adaptive_hybrid_verified` / `symbol`: The `APIRoute` class in `fastapi/routing.py` is a subclass of `BaseRoute` and is used to define routes for HTTP requests in a FastAPI application. — Symbol 'BaseRoute' was not found in parsed file 'fastapi/routing.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `cu-002` / `semantic_rag` / `symbol`: Therefore, based on the given evidence, I cannot provide an answer to what this function does. — Module 'does' is not present in the indexed repository and may be external; symbol 'Therefore, based on the given evidence, I cannot provide an answer to what this function does.' was not treated as a repository contradiction.
- `cu-002` / `hybrid_rag` / `symbol`: Therefore, based on the given evidence, I cannot provide a detailed answer about what the `get_route_handler` function does. — Module 'does' is not present in the indexed repository and may be external; symbol 'Therefore, based on the given evidence, I cannot provide a detailed answer about what the `get_route_handler` function does.' was not treated as a repository contradiction.
- `cu-005` / `semantic_rag` / `symbol`: This is evident from the `Item` class defined in `[docs_src/handling_errors/tutorial005.py:1]`, which is used in the `create_item` endpoint to validate the request body. — Symbol 'defined' was not found in parsed file 'docs_src/handling_errors/tutorial005.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `cu-005` / `hybrid_rag` / `symbol`: This is evident from the `Item` class defined in `[docs_src/handling_errors/tutorial005.py:1]`:

```python
class Item(BaseModel):
    title: str
    size: int
```

The `Item` class is a Pydantic model that defines the structure and types of the data expected in the request body. — Symbol 'defined' was not found in parsed file 'docs_src/handling_errors/tutorial005.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `da-002` / `llm_only` / `symbol`: The `BackgroundTasks` class is provided by the `fastapi` module, and it is imported from the `fastapi` package. — Symbol 'fastapi' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `llm_only` / `import`: This can be seen in the following import statement in the `fastapi/dependencies/utils.py` file:

```python
from fastapi import BackgroundTasks
```

[fastapi/dependencies/utils.py:1] — Import 'statement' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
- `da-002` / `semantic_rag` / `symbol`: The `BackgroundTasks` class is provided by the `fastapi` module and is imported from `fastapi` as well. — Symbol 'fastapi' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `semantic_rag` / `symbol`: This can be seen in the source code provided, where `BackgroundTasks` is imported directly from `fastapi` [fastapi/background.py:1]. — Symbol 'fastapi' was not found in parsed file 'fastapi/background.py'; it may be imported or external, so this is not treated as a repository contradiction.
- `da-002` / `hybrid_rag` / `symbol`: It is imported directly into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Symbol 'BackgroundTask' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `hybrid_rag` / `import`: It is imported directly into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Import 'it' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
- `da-002` / `adaptive_hybrid_verified` / `symbol`: The `BackgroundTasks` class is provided by the `starlette.background` module and is imported into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Symbol 'fastapi' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `adaptive_hybrid_verified` / `symbol`: The `BackgroundTasks` class is provided by the `starlette.background` module and is imported into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Symbol 'BackgroundTask' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `adaptive_hybrid_verified` / `symbol`: The `BackgroundTasks` class is provided by the `starlette.background` module and is imported into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Symbol 's' was not found in the global symbol index; it may be external or imported, so this is not treated as a repository contradiction.
- `da-002` / `adaptive_hybrid_verified` / `import`: The `BackgroundTasks` class is provided by the `starlette.background` module and is imported into FastAPI so that you can import it from `fastapi` and avoid accidentally importing the alternative `BackgroundTask` (without the `s` at the end) from `starlette.background`. — Import 'it' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
- `da-003` / `llm_only` / `import`: These re-exports allow users of the `fastapi/security` package to easily import and use these security primitives without needing to know the specific submodule they are in. — Import 'and' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
- `da-003` / `hybrid_rag` / `import`: These re-exports make it convenient for users of the `fastapi.security` package to import and use these security primitives directly from the `fastapi.security` namespace, without having to import them from their respective submodules. — Import 'and' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
- `da-003` / `hybrid_rag` / `import`: These re-exports make it convenient for users of the `fastapi.security` package to import and use these security primitives directly from the `fastapi.security` namespace, without having to import them from their respective submodules. — Import 'them' does not resolve within the indexed repository. It may be an external dependency, so it is not treated as a repository contradiction.
