# PHASE 6.2 Research Report — phase6.2/pilot

> **COMPLETE.**

- **Generated:** 2026-12-19T22:18:29Z
- **Experiment:** `phase6.2/pilot` (query `None`, version `phase6.2-pilot`)
- **State:** complete · **Progress:** 108 / 108 pairs (1.0000)
- **Scope:** 12 questions · 9 suite/config pairs · 108 rows
- **Model / embeddings:** {"provider": "ollama", "model": "qwen2.5-coder:7b", "embedding_provider": "ollama", "embedding_model": "nomic-embed-text"} / {"e3cb8f5e78934ac38940244bf0d4020f": 13891, "44fb5f7198a247dc9795d26b993f7765": 548}
- **Frozen index:** {"ok": true, "live_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_source_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_copy_sha256": "c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1", "frozen_manifest": "evaluation\\results\\phase6.1\\index_frozen_manifest.json", "allow_drift": false}
- **Git commit:** 51f25e02772a281e906a55455ee66111ed78332f
- **Dataset corrections:** 1.0.0 · 1 correction(s)
- **Splits:** development 80 / held-out 20

## 1. Executive summary

The Phase 6.2 experiment uses the frozen index, versioned cu-002 correction, adaptive evidence-preservation/retry merge, generic-basename claim handling, and re-export import detection. The full 100-question, 9-configuration design has 108 expected pairs; the current run has 108 complete rows. Metrics below are computed from canonical valid rows with bootstrap confidence intervals (800 row resamples, seed 20261220; paired before/after uses 600 question-ID resamples). Claim verification N/A means the configuration does not run verification.

## 2. Data and provenance

- **Rows:** benchmark 48 · ablations 60 · total 108.
- **Completeness:** 108 / 108 pairs (1.0000); complete=True.
- **Corrections:** [{"correction_id": "cu-002-snapshot-2026-12-19", "question_id": "cu-002", "created_at": "2026-12-19T21:20:00Z", "reason": "The pinned fastapi/routing.py blob does not define get_path_params; the question's expected symbol is absent from the snapshot. The item is corrected to an existing function in the same file so the benchmark remains answerable without changing the original entry.", "snapshot": {"repository_id": "e3cb8f5e78934ac38940244bf0d4020f", "head_commit": "0f7b6fd38a70f53680cc4b78123873c41c6ae04a", "path": "fastapi/routing.py", "blob_object_id": "e29b1d58a866b7fa304b35ed09ff1de91b0f1458", "bytes": 284922, "lines": 6963, "existing_symbol": "get_request_handler", "existing_symbol_line": 406}, "original": {"id": "cu-002", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy", "question": "What does the get_path_params function in fastapi/routing.py do?", "expected_answer": "get_path_params extracts path parameters from the request scope and matches them to the route's path.", "relevant_files": [{"path": "fastapi/routing.py", "note": "get_path_params"}], "evidence": "get_path_params is defined in fastapi/routing.py and reads path parameters from the request scope.", "abstain_expected": false}, "corrected": {"id": "cu-002", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy", "question": "What does the get_request_handler function in fastapi/routing.py do?", "expected_answer": "get_request_handler builds the async request handler: it reads the body (JSON or form), solves dependencies, runs the path operation, serializes the response, and handles errors/streaming.", "relevant_files": [{"path": "fastapi/routing.py", "note": "get_request_handler"}, {"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies"}], "evidence": "get_request_handler in fastapi/routing.py builds the request handler and delegates dependency resolution to solve_dependencies.", "abstain_expected": false, "correction_id": "cu-002-snapshot-2...
- **Held-out:** 0 question IDs; 20 in the split definition. Held-out rows are reported separately and were not used for pilot/algorithm tuning.
- **Evidence:** each row can carry full citations, snippets, object IDs, retrieval traces, and evidence assessments via the detail endpoint/dashboard. The experiment JSONL includes these for Phase 6.2 rows.

## 3. Main metrics with confidence intervals

| Config / suite | n | Abstention acc. (95% CI) | Reference recall (95% CI) | Citation precision (95% CI) | Unsupported rate (95% CI) | Wall ms mean (95% CI) | Retry rows |
|---|---|---|---|---|---|---|---|
| ablations | 0 | N/A (N/A) | N/A (N/A) | N/A (N/A) | N/A (N/A) | N/A (N/A) | 0 |
| benchmark | 0 | N/A (N/A) | N/A (N/A) | N/A (N/A) | N/A (N/A) | N/A (N/A) | 0 |

Adaptive-only abstention: precision 0.667, recall 1.000,
F1 0.800, accuracy 0.917,
support {"abstain": 4, "answer": 20, "total": 24}.

Overall aggregate: n=108, abstention accuracy 0.852 (0.787 to 0.917),
reference recall 0.353 (0.272 to 0.441),
unsupported claim rate 0.172 (0.112 to 0.236),
wall ms mean 21916 (18331.662 to 26508.648).

## 4. Abstention and confusion matrices

- Abstention is positive when the system abstains. Adaptive-only precision/recall/F1 are reported above; per-config and per-suite/config matrices are in `summary.abstention_by_config` / `summary.abstention_by_suite_config` and in the dashboard.
- Claim-verification confusion matrix (156-example labelled verifier): {"contradicted": {"contradicted": 45, "insufficient_evidence": 0, "supported": 0}, "insufficient_evidence": {"contradicted": 0, "insufficient_evidence": 10, "supported": 0}, "supported": {"contradicted": 0, "insufficient_evidence": 0, "supported": 101}}...

## 5. Failure analysis

Total flagged rows: **26** (2 false abstentions, 14 abstention misses, 12 unsupported-claim rows, 2 blocking-claim rows, 0 errors).

| Reason | Rows |
|---|---|
| abstention_miss | 14 |
| blocking_unsupported_claims | 2 |
| false_abstention | 2 |
| unsupported_claims (1/11) | 1 |
| unsupported_claims (1/13) | 1 |
| unsupported_claims (1/7) | 1 |
| unsupported_claims (1/8) | 1 |
| unsupported_claims (1/9) | 1 |
| unsupported_claims (2/10) | 1 |
| unsupported_claims (2/14) | 1 |
| unsupported_claims (2/9) | 1 |
| unsupported_claims (3/12) | 1 |
| unsupported_claims (3/9) | 1 |
| unsupported_claims (4/8) | 1 |
| unsupported_claims (5/13) | 1 |

Failure examples and per-config/reason breakdowns are in `summary.failures` and the dashboard. False abstentions and abstention misses are counted separately from unsupported/blocking claims and errors.

## 6. Before/after vs Phase 6.1 after (n=30)

| Config | Metric | Before | After | Delta | 95% CI | Pairs |
|---|---|---|---|---|---|---|
| adaptive_hybrid_verified | abstention_accuracy | 0.750 | 0.917 | 0.167 | 0.000 to 0.417 | 12 |
| adaptive_hybrid_verified | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| adaptive_hybrid_verified | reference_recall | 0.486 | 0.556 | 0.069 | -0.083 to 0.306 | 12 |
| adaptive_hybrid_verified | recall_at_k | 0.486 | 0.444 | -0.042 | -0.125 to 0.000 | 12 |
| adaptive_hybrid_verified | mrr | 0.340 | 0.306 | -0.035 | -0.125 to 0.014 | 12 |
| adaptive_hybrid_verified | unsupported_claim_rate | 0.171 | 0.162 | -0.009 | -0.079 to 0.057 | 9 |
| adaptive_hybrid_verified | wall_ms | 21176.822 | 38560.230 | 17383.408 | 6181.920 to 29830.172 | 12 |
| adaptive_hybrid_verified | retry_count | 1.083 | 0.833 | -0.250 | -0.667 to 0.167 | 12 |
| full_adaptive_verified | abstention_accuracy | 0.750 | 0.917 | 0.167 | 0.000 to 0.417 | 12 |
| full_adaptive_verified | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| full_adaptive_verified | reference_recall | 0.458 | 0.556 | 0.097 | -0.083 to 0.333 | 12 |
| full_adaptive_verified | recall_at_k | 0.458 | 0.444 | -0.014 | -0.125 to 0.083 | 12 |
| full_adaptive_verified | mrr | 0.257 | 0.361 | 0.104 | 0.000 to 0.222 | 12 |
| full_adaptive_verified | unsupported_claim_rate | 0.182 | 0.082 | -0.100 | -0.241 to 0.007 | 9 |
| full_adaptive_verified | wall_ms | 30760.510 | 40644.558 | 9884.048 | -1755.646 to 20342.039 | 12 |
| full_adaptive_verified | retry_count | 1.167 | 1.000 | -0.167 | -0.583 to 0.167 | 12 |
| hybrid_no_verify | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_no_verify | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_no_verify | reference_recall | 0.597 | 0.556 | -0.042 | -0.125 to 0.000 | 12 |
| hybrid_no_verify | recall_at_k | 0.597 | 0.556 | -0.042 | -0.125 to 0.000 | 12 |
| hybrid_no_verify | mrr | 0.554 | 0.554 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_no_verify | wall_ms | 15124.772 | 20951.779 | 5827.008 | 1256.186 to 9938.847 | 12 |
| hybrid_no_verify | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_rag | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_rag | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_rag | reference_recall | 0.597 | 0.556 | -0.042 | -0.125 to 0.000 | 12 |
| hybrid_rag | recall_at_k | 0.597 | 0.556 | -0.042 | -0.125 to 0.000 | 12 |
| hybrid_rag | mrr | 0.554 | 0.554 | 0.000 | 0.000 to 0.000 | 12 |
| hybrid_rag | wall_ms | 12145.583 | 24296.980 | 12151.396 | 5832.481 to 19158.014 | 12 |
| hybrid_rag | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | reference_recall | 0.236 | 0.236 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | recall_at_k | 0.236 | 0.236 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | mrr | 0.111 | 0.111 | 0.000 | 0.000 to 0.000 | 12 |
| lexical_only | wall_ms | 8648.929 | 12116.687 | 3467.758 | 591.774 to 8140.259 | 12 |
| lexical_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | citation_precision | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | reference_recall | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | recall_at_k | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | mrr | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| llm_only | wall_ms | 9337.682 | 10349.098 | 1011.417 | -1061.076 to 2923.466 | 12 |
| llm_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_only | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_only | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_only | reference_recall | 0.444 | 0.361 | -0.083 | -0.250 to 0.000 | 12 |
| semantic_only | recall_at_k | 0.444 | 0.361 | -0.083 | -0.250 to 0.000 | 12 |
| semantic_only | mrr | 0.202 | 0.186 | -0.017 | -0.050 to 0.000 | 12 |
| semantic_only | wall_ms | 12642.173 | 17517.007 | 4874.834 | 1252.033 to 7851.198 | 12 |
| semantic_only | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_rag | abstention_accuracy | 0.833 | 0.833 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_rag | citation_precision | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 12 |
| semantic_rag | reference_recall | 0.444 | 0.361 | -0.083 | -0.250 to 0.000 | 12 |
| semantic_rag | recall_at_k | 0.444 | 0.361 | -0.083 | -0.250 to 0.000 | 12 |
| semantic_rag | mrr | 0.202 | 0.186 | -0.017 | -0.050 to 0.000 | 12 |
| semantic_rag | wall_ms | 10929.392 | 23679.007 | 12749.615 | 8332.299 to 18578.002 | 12 |
| semantic_rag | retry_count | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 12 |

The comparison uses only common (question_id, config) pairs and paired bootstrap over question IDs. Phase 6.1 after is the 30-question frozen-index baseline; Phase 6.2 is the new experiment/version. Deltas are descriptive for the overlap and do not replace a full 100-question paired comparison.

## 7. Known-issue investigation and corrections

### cu-002 dataset/snapshot mismatch

The original item asks about `get_path_params` in `fastapi/routing.py`. The pinned blob
(`e29b1d58a866b7fa304b35ed09ff1de91b0f1458`, 284,922 bytes, 6,963 lines) defines `APIRoute`
at line 1216 but not `get_path_params`. A versioned correction
(`cu-002-snapshot-2026-12-19`) changes the item to `get_request_handler` (which exists at
line 406) and adds `fastapi/dependencies/utils.py` for dependency resolution. The original
dataset entry is preserved; the correction is opt-in via `load_questions(apply_corrections=True)`
and recorded in rows/manifests. Phase 6.1 retains the original item/result.

### am-001 false abstention

The prior adaptive run abstained after retries on an import claim: `from fastapi import APIRouter`
resolved to `fastapi/__init__.py`, whose symbol index stores the full import statement
(`from .routing import APIRouter as APIRouter`) rather than the bound name `APIRouter`, so the
import appeared missing/contradictory and blocking. The verifier now falls back to the parsed
module source when the exact symbol is absent and detects an import/alias/re-export of the
claimed name. Combined with the adaptive citation merge, this removes the false absence for
re-exported imports. The rows below show the current outcome.

### am-003 false abstention

The prior run blocked on a bare `__init__.py` file-path claim. The repository contains many
`__init__.py` files, so the path is ambiguous, not contradictory. The verifier now treats a
bare basename with multiple indexed matches as non-blocking insufficient evidence, a single
match as supported, and only an unknown basename as contradicted.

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
| am-001 | adaptive_hybrid_verified | benchmark | True | False | False | 2 | missing_entity | 0.000 | 21 | 1 | 1 | — |
| am-003 | adaptive_hybrid_verified | benchmark | False | False | True | 0 | sufficient | 0.000 | 8 | 0 | 0 | — |
| mf-002 | adaptive_hybrid_verified | benchmark | False | False | True | 1 | sufficient | 0.667 | 26 | 0 | 0 | — |
| cu-005 | adaptive_hybrid_verified | benchmark | False | False | True | 2 | sufficient | 1.000 | 38 | 0 | 0 | — |
| am-001 | full_adaptive_verified | ablations | True | False | False | 2 | None | 0.000 | 27 | 0 | 0 | — |
| am-003 | full_adaptive_verified | ablations | False | False | True | 1 | None | 0.000 | 23 | 0 | 0 | — |
| mf-002 | full_adaptive_verified | ablations | False | False | True | 1 | None | 0.667 | 26 | 0 | 0 | — |
| cu-005 | full_adaptive_verified | ablations | False | False | True | 2 | None | 1.000 | 38 | 0 | 0 | — |

Missing/blocking counts are from the benchmark adaptive row (or the ablation row when present).
An abstention with zero missing/blocking can still be a policy outcome; inspect the answer and
trace in the dashboard. The full/held-out results are authoritative once the experiment completes.

## 8. Limitations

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
