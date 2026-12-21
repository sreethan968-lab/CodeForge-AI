# PHASE 6.2 Research Report — phase6.2

> **COMPLETE.**

- **Generated:** 2026-12-20T09:57:50Z
- **Experiment:** `phase6.2` (query `None`, version `phase6.2`)
- **State:** complete · **Progress:** 900 / 900 pairs (1.0000)
- **Scope:** 100 questions · 9 suite/config pairs · 900 rows
- **Model / embeddings:** {"provider": "ollama", "model": "qwen2.5-coder:7b", "embedding_provider": "ollama", "embedding_model": "nomic-embed-text"} / {"e3cb8f5e78934ac38940244bf0d4020f": 13891, "44fb5f7198a247dc9795d26b993f7765": 548}
- **Frozen index:** {"ok": true, "live_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_source_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_copy_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_manifest": "evaluation\\results\\phase6.1\\index_frozen_manifest.json", "allow_drift": false}
- **Git commit:** 51f25e02772a281e906a55455ee66111ed78332f
- **Dataset corrections:** 1.0.0 · 1 correction(s)
- **Splits:** development 80 / held-out 20

## 1. Executive summary

The Phase 6.2 experiment uses the frozen index, versioned cu-002 correction, adaptive evidence-preservation/retry merge, generic-basename claim handling, and re-export import detection. The full 100-question, 9-configuration design has 900 expected pairs; the current run has 900 complete rows. Metrics below are computed from canonical valid rows with bootstrap confidence intervals (800 row resamples, seed 20261220; paired before/after uses 600 question-ID resamples). Claim verification N/A means the configuration does not run verification.

## 2. Data and provenance

- **Rows:** benchmark 400 · ablations 500 · total 900.
- **Completeness:** 900 / 900 pairs (1.0000); complete=True.
- **Corrections:** [{"correction_id": "cu-002-snapshot-2026-12-19", "question_id": "cu-002", "created_at": "2026-12-19T21:20:00Z", "reason": "The pinned fastapi/routing.py blob does not define get_path_params; the question's expected symbol is absent from the snapshot. The item is corrected to an existing function in the same file so the benchmark remains answerable without changing the original entry.", "snapshot": {"repository_id": "e3cb8f5e78934ac38940244bf0d4020f", "head_commit": "0f7b6fd38a70f53680cc4b78123873c41c6ae04a", "path": "fastapi/routing.py", "blob_object_id": "e29b1d58a866b7fa304b35ed09ff1de91b0f1458", "bytes": 284922, "lines": 6963, "existing_symbol": "get_request_handler", "existing_symbol_line": 406}, "original": {"id": "cu-002", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy", "question": "What does the get_path_params function in fastapi/routing.py do?", "expected_answer": "get_path_params extracts path parameters from the request scope and matches them to the route's path.", "relevant_files": [{"path": "fastapi/routing.py", "note": "get_path_params"}], "evidence": "get_path_params is defined in fastapi/routing.py and reads path parameters from the request scope.", "abstain_expected": false}, "corrected": {"id": "cu-002", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy", "question": "What does the get_request_handler function in fastapi/routing.py do?", "expected_answer": "get_request_handler builds the async request handler: it reads the body (JSON or form), solves dependencies, runs the path operation, serializes the response, and handles errors/streaming.", "relevant_files": [{"path": "fastapi/routing.py", "note": "get_request_handler"}, {"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies"}], "evidence": "get_request_handler in fastapi/routing.py builds the request handler and delegates dependency resolution to solve_dependencies.", "abstain_expected": false, "correction_id": "cu-002-snapshot-2...
- **Held-out:** 20 question IDs; 20 in the split definition. Held-out rows are reported separately and were not used for pilot/algorithm tuning.
- **Evidence:** each row can carry full citations, snippets, object IDs, retrieval traces, and evidence assessments via the detail endpoint/dashboard. The experiment JSONL includes these for Phase 6.2 rows.

## 3. Main metrics with confidence intervals

| Config / suite | n | Abstention acc. (95% CI) | Reference recall (95% CI) | Citation precision (95% CI) | Unsupported rate (95% CI) | Wall ms mean (95% CI) | Retry rows |
|---|---|---|---|---|---|---|---|
| ablations/full_adaptive_verified | 100 | 0.900 (0.840 to 0.960) | 0.550 (0.458 to 0.642) | 1.000 (1.000 to 1.000) | 0.186 (0.146 to 0.227) | 25616 (21095.282 to 31030.188) | 27 |
| ablations/hybrid_no_verify | 100 | 0.860 (0.790 to 0.920) | 0.540 (0.453 to 0.633) | 1.000 (1.000 to 1.000) | N/A (N/A) | 17697 (16221.576 to 19507.381) | 0 |
| ablations/lexical_only | 100 | 0.860 (0.790 to 0.920) | 0.380 (0.292 to 0.467) | 1.000 (1.000 to 1.000) | N/A (N/A) | 7778 (6914.096 to 8734.170) | 0 |
| ablations/llm_only | 100 | 0.860 (0.790 to 0.920) | 0.000 (0.000 to 0.000) | 0.000 (0.000 to 0.000) | N/A (N/A) | 9124 (7855.501 to 10512.991) | 0 |
| ablations/semantic_only | 100 | 0.860 (0.790 to 0.920) | 0.345 (0.260 to 0.432) | 1.000 (1.000 to 1.000) | N/A (N/A) | 15989 (14653.521 to 17557.015) | 0 |
| benchmark/adaptive_hybrid_verified | 100 | 0.920 (0.860 to 0.970) | 0.540 (0.453 to 0.633) | 1.000 (1.000 to 1.000) | 0.159 (0.125 to 0.193) | 26207 (22687.485 to 30212.582) | 21 |
| benchmark/hybrid_rag | 100 | 0.860 (0.790 to 0.920) | 0.540 (0.453 to 0.633) | 1.000 (1.000 to 1.000) | N/A (N/A) | 23081 (21406.452 to 25000.366) | 0 |
| benchmark/llm_only | 100 | 0.860 (0.790 to 0.920) | 0.000 (0.000 to 0.000) | 0.000 (0.000 to 0.000) | N/A (N/A) | 9728 (8403.564 to 11171.172) | 0 |
| benchmark/semantic_rag | 100 | 0.860 (0.790 to 0.920) | 0.345 (0.260 to 0.432) | 1.000 (1.000 to 1.000) | N/A (N/A) | 21883 (20104.093 to 23610.398) | 0 |

Adaptive-only abstention: precision 0.647, recall 0.786,
F1 0.710, accuracy 0.910,
support {"abstain": 28, "answer": 172, "total": 200}.

Overall aggregate: n=900, abstention accuracy 0.871 (0.847 to 0.892),
reference recall 0.360 (0.329 to 0.390),
unsupported claim rate 0.173 (0.147 to 0.200),
wall ms mean 17456 (16606.921 to 18416.867).

## 4. Abstention and confusion matrices

- Abstention is positive when the system abstains. Adaptive-only precision/recall/F1 are reported above; per-config and per-suite/config matrices are in `summary.abstention_by_config` / `summary.abstention_by_suite_config` and in the dashboard.
- Claim-verification confusion matrix (156-example labelled verifier): {"contradicted": {"contradicted": 45, "insufficient_evidence": 0, "supported": 0}, "insufficient_evidence": {"contradicted": 0, "insufficient_evidence": 10, "supported": 0}, "supported": {"contradicted": 0, "insufficient_evidence": 0, "supported": 101}}...

## 5. Failure analysis

Total flagged rows: **193** (12 false abstentions, 104 abstention misses, 92 unsupported-claim rows, 12 blocking-claim rows, 0 errors).

| Reason | Rows |
|---|---|
| abstention_miss | 104 |
| blocking_unsupported_claims | 12 |
| false_abstention | 12 |
| unsupported_claims (1/10) | 3 |
| unsupported_claims (1/11) | 3 |
| unsupported_claims (1/3) | 1 |
| unsupported_claims (1/4) | 2 |
| unsupported_claims (1/5) | 2 |
| unsupported_claims (1/6) | 3 |
| unsupported_claims (1/7) | 10 |
| unsupported_claims (1/8) | 8 |
| unsupported_claims (1/9) | 2 |
| unsupported_claims (2/10) | 1 |
| unsupported_claims (2/11) | 4 |
| unsupported_claims (2/13) | 2 |
| unsupported_claims (2/7) | 4 |
| unsupported_claims (2/8) | 2 |
| unsupported_claims (2/9) | 6 |
| unsupported_claims (3/10) | 2 |
| unsupported_claims (3/11) | 2 |
| unsupported_claims (3/13) | 2 |
| unsupported_claims (3/14) | 1 |
| unsupported_claims (3/15) | 2 |
| unsupported_claims (3/16) | 1 |
| unsupported_claims (3/6) | 1 |
| unsupported_claims (3/8) | 1 |
| unsupported_claims (3/9) | 1 |
| unsupported_claims (4/10) | 2 |
| unsupported_claims (4/11) | 2 |
| unsupported_claims (4/12) | 1 |
| unsupported_claims (4/13) | 1 |
| unsupported_claims (4/14) | 1 |
| unsupported_claims (4/16) | 1 |
| unsupported_claims (4/7) | 1 |
| unsupported_claims (4/9) | 2 |
| unsupported_claims (5/10) | 1 |
| unsupported_claims (5/11) | 1 |
| unsupported_claims (5/14) | 1 |
| unsupported_claims (5/15) | 1 |
| unsupported_claims (5/17) | 1 |
| unsupported_claims (5/18) | 1 |
| unsupported_claims (5/7) | 2 |
| unsupported_claims (5/8) | 3 |
| unsupported_claims (7/13) | 1 |
| unsupported_claims (7/16) | 2 |
| unsupported_claims (8/20) | 1 |

Failure examples and per-config/reason breakdowns are in `summary.failures` and the dashboard. False abstentions and abstention misses are counted separately from unsupported/blocking claims and errors.

## 6. Held-out metrics (reported separately)

| Split | Rows | Errors | Abstained | Abstention acc. | Citation precision | Reference recall | Unsupported rate | Wall ms mean | Retry rows |
|---|---|---|---|---|---|---|---|---|---|
| development | 720 | 0 | 34 | 0.851 | 0.778 | 0.332 | 0.186 | 17766 | 47 |
| held_out | 180 | 0 | 0 | 0.950 | 0.778 | 0.471 | 0.122 | 16217 | 1 |

Held-out rows are reported separately and are not mixed into the main table; development/held-out counts use the same canonical valid rows and bootstrap logic.

## 7. Before/after vs Phase 6.1 after (n=30)

| Config | Metric | Before | After | Delta | 95% CI | Pairs |
|---|---|---|---|---|---|---|
| adaptive_hybrid_verified | abstention_accuracy | 0.900 | 1.000 | 0.100 | 0.033 to 0.233 | 30 |
| adaptive_hybrid_verified | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| adaptive_hybrid_verified | reference_recall | 0.467 | 0.494 | 0.028 | -0.033 to 0.117 | 30 |
| adaptive_hybrid_verified | recall_at_k | 0.467 | 0.461 | -0.006 | -0.050 to 0.033 | 30 |
| adaptive_hybrid_verified | mrr | 0.317 | 0.291 | -0.026 | -0.085 to 0.006 | 30 |
| adaptive_hybrid_verified | unsupported_claim_rate | 0.149 | 0.125 | -0.024 | -0.053 to 0.004 | 25 |
| adaptive_hybrid_verified | wall_ms | 18879.165 | 26410.847 | 7531.682 | 1664.872 to 13272.917 | 30 |
| adaptive_hybrid_verified | retry_count | 0.633 | 0.467 | -0.167 | -0.433 to 0.100 | 30 |
| full_adaptive_verified | abstention_accuracy | 0.900 | 0.967 | 0.067 | -0.067 to 0.200 | 30 |
| full_adaptive_verified | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| full_adaptive_verified | reference_recall | 0.456 | 0.494 | 0.039 | -0.028 to 0.139 | 30 |
| full_adaptive_verified | recall_at_k | 0.456 | 0.461 | 0.006 | -0.044 to 0.067 | 30 |
| full_adaptive_verified | mrr | 0.284 | 0.291 | 0.007 | -0.076 to 0.104 | 30 |
| full_adaptive_verified | unsupported_claim_rate | 0.154 | 0.125 | -0.029 | -0.101 to 0.045 | 25 |
| full_adaptive_verified | wall_ms | 23631.675 | 24094.791 | 463.116 | -7911.545 to 7895.157 | 30 |
| full_adaptive_verified | retry_count | 0.667 | 0.500 | -0.167 | -0.433 to 0.033 | 30 |
| hybrid_no_verify | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_no_verify | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_no_verify | reference_recall | 0.511 | 0.494 | -0.017 | -0.050 to 0.000 | 30 |
| hybrid_no_verify | recall_at_k | 0.511 | 0.494 | -0.017 | -0.050 to 0.000 | 30 |
| hybrid_no_verify | mrr | 0.424 | 0.424 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_no_verify | wall_ms | 15761.596 | 17928.810 | 2167.214 | -414.373 to 4758.616 | 30 |
| hybrid_no_verify | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_rag | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_rag | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_rag | reference_recall | 0.511 | 0.494 | -0.017 | -0.050 to 0.000 | 30 |
| hybrid_rag | recall_at_k | 0.511 | 0.494 | -0.017 | -0.050 to 0.000 | 30 |
| hybrid_rag | mrr | 0.424 | 0.424 | 0.000 | 0.000 to 0.000 | 30 |
| hybrid_rag | wall_ms | 13809.808 | 23141.003 | 9331.195 | 6977.342 to 11802.246 | 30 |
| hybrid_rag | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | reference_recall | 0.267 | 0.267 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | recall_at_k | 0.267 | 0.267 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | mrr | 0.123 | 0.123 | 0.000 | 0.000 to 0.000 | 30 |
| lexical_only | wall_ms | 7508.385 | 8377.294 | 868.909 | -140.049 to 2122.973 | 30 |
| lexical_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | citation_precision | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | reference_recall | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | recall_at_k | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | mrr | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| llm_only | wall_ms | 8109.479 | 9428.543 | 1319.064 | -331.153 to 3064.310 | 30 |
| llm_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_only | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_only | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_only | reference_recall | 0.272 | 0.239 | -0.033 | -0.100 to 0.000 | 30 |
| semantic_only | recall_at_k | 0.272 | 0.239 | -0.033 | -0.100 to 0.000 | 30 |
| semantic_only | mrr | 0.121 | 0.114 | -0.007 | -0.020 to 0.000 | 30 |
| semantic_only | wall_ms | 13107.564 | 15781.562 | 2673.997 | 104.300 to 5015.550 | 30 |
| semantic_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_rag | abstention_accuracy | 0.867 | 0.867 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_rag | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 30 |
| semantic_rag | reference_recall | 0.272 | 0.239 | -0.033 | -0.100 to 0.000 | 30 |
| semantic_rag | recall_at_k | 0.272 | 0.239 | -0.033 | -0.100 to 0.000 | 30 |
| semantic_rag | mrr | 0.121 | 0.114 | -0.007 | -0.020 to 0.000 | 30 |
| semantic_rag | wall_ms | 12548.024 | 20965.248 | 8417.224 | 5966.956 to 11049.680 | 30 |
| semantic_rag | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 30 |

The comparison uses only common (question_id, config) pairs and paired bootstrap over question IDs. Phase 6.1 after is the 30-question frozen-index baseline; Phase 6.2 is the new experiment/version. Deltas are descriptive for the overlap and do not replace a full 100-question paired comparison.

## 8. Known-issue investigation and corrections

### cu-002 dataset/snapshot mismatch

The original item asks about `get_path_params` in `fastapi/routing.py`. The pinned blob
(`e29b1d58a866b7fa304b35ed09ff1de91b0f1458`, 284,922 bytes, 6,963 lines) defines `APIRoute`
at line 1216 but not `get_path_params`. A versioned correction
(`cu-002-snapshot-2026-12-19`) changes the item to `get_request_handler` (which exists at
line 406) and adds `fastapi/dependencies/utils.py` for dependency resolution. The original
dataset entry is preserved; the correction is opt-in via `load_questions(apply_corrections=True)`
and recorded in rows/manifests. Phase 6.1 retains the original item/result.

### am-001 open-ended middleware question (empty reference paths)

The dataset entry is ambiguous with `relevant_files: []`; the expected answer is open. The full
adaptive row retrieved `docs_src/middleware/tutorial001.py` plus telemetry/middleware/background-task
sources, described a pure ASGI/`@app.middleware("http")` timer, and included the tutorial example.
Evidence is sufficient with 8 citations; 5 claims were checked (4 supported, 1 non-blocking
unsupported), with no missing/blocking entities. Recall is 0.0 because the dataset has no reference
paths to match, not because the row abstained or missed the source. The separate re-export and
`__init__.py` basename fixes address import/path ambiguity elsewhere; they are not the cause of this
row's 0.0 recall.

### am-003 open-ended structure question (empty reference paths)

The dataset entry is ambiguous with `relevant_files: []`; the expected answer is open. The full
adaptive and full_adaptive rows retrieved `docs/en/docs/tutorial/bigger-applications.md`,
`fastapi/routing.py`, `fastapi/applications.py`, and `docs_src/bigger_applications/app/main.py`, and
described APIRouter/`include_router` plus feature/directory organization. Evidence is sufficient
with 8 citations; full_adaptive has 5/5 supported claims, while adaptive has 5 supported and 1
non-blocking insufficient claim, with no missing/blocking entities. Recall is 0.0 because there are
no reference paths to match, not because the row abstained or missed the source. The `__init__.py`
basename rule is a verifier behavior for ambiguous paths, not the cause of this row's recall.

### Adaptive recall below hybrid

The retry path retrieved a fresh hybrid result and replaced the refined/initial citation set,
discarding useful evidence. The retry now merges previous citations before reranking and
assessment, with trace fields `previous_citation_count`, `fresh_citation_count`,
`merged_citation_count`, and `merged_from_previous`. This preserves evidence subject to the
existing relevance/context limits and restores recall for questions such as mf-002/cu-005.
The full_adaptive_verified ablation rows now copy the adaptive trace/assessment/quality fields.

### Known-issue rows

| Question | Config | Suite | Abstained | Expected | Correct | Retries | Status | Recall | Citations | Missing | Blocking | Correction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cu-002 | adaptive_hybrid_verified | benchmark | False | False | True | 0 | sufficient | 0.500 | 11 | 0 | 0 | cu-002-snapshot-2026-12-19 |
| am-001 | adaptive_hybrid_verified | benchmark | False | False | True | 0 | sufficient | 0.000 | 8 | 0 | 0 | — |
| am-003 | adaptive_hybrid_verified | benchmark | False | False | True | 0 | sufficient | 0.000 | 8 | 0 | 0 | — |
| mf-002 | adaptive_hybrid_verified | benchmark | False | False | True | 0 | sufficient | 0.667 | 8 | 0 | 0 | — |
| cu-005 | adaptive_hybrid_verified | benchmark | False | False | True | 2 | sufficient | 1.000 | 38 | 0 | 0 | — |
| am-001 | full_adaptive_verified | ablations | False | False | True | 0 | None | 0.000 | 8 | 0 | 0 | — |
| am-003 | full_adaptive_verified | ablations | False | False | True | 0 | None | 0.000 | 8 | 0 | 0 | — |
| mf-002 | full_adaptive_verified | ablations | False | False | True | 0 | None | 0.667 | 8 | 0 | 0 | — |
| cu-005 | full_adaptive_verified | ablations | False | False | True | 2 | None | 1.000 | 42 | 0 | 0 | — |

Missing/blocking counts are from the benchmark adaptive row (or the ablation row when present).
An abstention with zero missing/blocking can still be a policy outcome; inspect the answer and
trace in the dashboard. The full/held-out results are authoritative once the experiment completes.

## 9. Limitations

- **Completeness/versioning:** this report is generated from the selected experiment. If the run
  is incomplete/partial, metrics are not final; regenerate after completion or after a paused
  resume. Experiment changes are versioned in the directory/experiment version; prior Phase 6.1
  results remain preserved.
- **Design:** 100 questions, 9 configurations, 80 development / 20 held-out. The 30 preliminary
  questions were development/over-sampled; the full run reruns all 100 for a consistent version.
  Bootstrap intervals quantify row sampling uncertainty, not distribution shift or human judgment.
- **Before/after:** the Phase 6.1 baseline is n=30; paired comparisons cover common question/config
  pairs only. Latency is machine/model-load dependent; Ollama reports zero token usage, so token/cost
  metrics are unavailable (use latency/context_chars).
- **Verification:** claim verification is deterministic and snapshot-based; behavioral claims remain
  non-blocking/insufficient. The 156-example labelled verifier set is a regression/sanity set, not a
  production accuracy estimate. Snippet/import/revision provenance is preserved for Phase 6.2 rows.
- **Index consistency:** the live database was restored from the frozen copy when its byte hash drifted
  after test activity; all table counts matched the frozen copy. The manifest was refreshed with the
  frozen hash and a refreeze record; Phase 6.1 artifacts retain their original manifest.
- **No human evaluation, significance testing, or paid/additional models.** Results use local Ollama
  models and the existing frozen index. Do not treat the metrics as production accuracy.

## 9. Reproducibility

```powershell
# Run/resume the Phase 6.2 experiment (all 100 questions, both suites)
python evaluationun_phase62.py --all --suite both --results-dir evaluation/results/phase6.2 --experiment-version phase6.2

# Pause/resume via the control file or the dashboard API
# pause.flag in the experiment directory; POST /api/evaluation/pause|resume

# Regenerate this report and the dashboard payload
python evaluationeport_phase62.py --experiment phase6.2
python -m evaluation.dashboard_data --experiment phase6.2
```

The runner appends valid rows, skips completed pairs for the same experiment version, records errors
in `errors.jsonl`, writes `run_status.json` after every row with throughput/ETA, and honors a pause
file between rows. A lock file prevents concurrent inference.
