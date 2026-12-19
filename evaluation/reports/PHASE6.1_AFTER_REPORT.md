# PHASE6.1 AFTER Research Evaluation Report — n=30

> **PHASE6.1 AFTER RESULTS ONLY (n=30).** This report covers the 30-question preliminary subset after the Phase 6.1 retrieval, embedding, claim-verification, and adaptive-RAG changes. The full 100-question benchmark is incomplete (30/100 questions) and 630 configurations remain untouched. These numbers are descriptive before/after evidence for the subset, not final full-benchmark estimates.

- **Generated:** 2026-12-19T20:40:19Z
- **Branch:** `feature/research-upgrade`
- **Model / provider:** `qwen2.5-coder:7b` via local Ollama
- **Questions:** 30 (25 fastapi, 5 codeforge_ai)
- **Configurations:** 4 benchmark architectures + 5 ablation variants = 9
- **After completeness:** benchmark 120/120 valid rows; ablations 150/150 valid rows; error rows 0
- **Before completeness (n=30 baseline):** benchmark 120/120; ablations 150/150
- **After results:** `evaluation/results/phase6.1/after/benchmark.jsonl` and `ablations.jsonl`
- **Before results preserved:** `evaluation/results/benchmark.jsonl` and `ablations.jsonl`
- **Frozen index:** verified by `evaluation/run_after.py`; live database SHA256 `3b6f559e278b011f686ec294be60d6d474a672f58b489d7e178a7c03df4f68a2`

## 1. Executive summary

The after-run completed 120/120 benchmark and 150/150 ablation rows for the 30-question subset with 0 error rows. The comparison below uses the preserved n=30 baseline rows as the before condition and the frozen-index after rows as the after condition. The main changes to inspect are reference recall, citation precision, abstention accuracy, unsupported claims, and latency; the data-driven observations are in sections 4–9. The full 100-question benchmark and the remaining 630 configurations were not restarted, and this report does not claim final full-benchmark performance.

## 2. Question and configuration design

The 30-question selection is a stratified coverage sample: all 7 categories, both repositories, 4 of 14 nonexistent abstention items, 2 of 4 ambiguous items, 2 of 4 misleading items, and 5 of 19 codeforge_ai items. It intentionally over-samples rare categories, so category counts are not proportional to the full dataset.

| Category | Questions | fastapi | codeforge_ai | Abstain expected |
|---|---|---|---|---|
| ambiguous | 2 | 2 | 0 | 0 |
| code_understanding | 7 | 5 | 2 | 0 |
| debugging | 4 | 4 | 0 | 0 |
| dependency_analysis | 6 | 5 | 1 | 0 |
| misleading | 2 | 2 | 0 | 0 |
| multi_file | 5 | 4 | 1 | 0 |
| nonexistent | 4 | 3 | 1 | 4 |

The nine configurations are the same as the preliminary run: `llm_only`, `semantic_rag`, `hybrid_rag`, and `adaptive_hybrid_verified` in the benchmark, plus `llm_only`, `semantic_only`, `lexical_only`, `hybrid_no_verify`, and `full_adaptive_verified` in the ablations.

## 3. Completeness and data provenance

| Condition | Suite | Expected rows | Complete rows | Missing pairs | Raw rows | Error rows |
|---|---|---|---|---|---|---|
| after | benchmark (4 configs) | 120 | 120 | 0 | 120 | 0 |
| after | ablations (5 configs) | 150 | 150 | 0 | 150 | 0 |
| before | benchmark (4 configs) | 120 | 120 | 0 | 120 | 0 |
| before | ablations (5 configs) | 150 | 150 | 0 | 151 | 0 |

All canonical after rows for the 30 questions are valid with 0 error rows. The raw after JSONL contains the pilot rows and the new full-30 rows; canonical analysis uses the latest valid row per (question_id, configuration). Before rows are the preserved n=30 baseline and were not modified. The frozen index was verified before the after-run by `evaluation/run_after.py`; the after-run status is recorded in `evaluation/results/phase6.1/after/run_status.json`. The full benchmark remains at 30/100 questions; 70 questions and 630 configurations remain untouched and resumable.

## 4. Main benchmark results after (n=30 per architecture)

| Architecture | n | Errors | Abstention acc. | Citation precision | Reference recall | Recall@K | MRR | Claims total | Claims supported | Claims unsupported | Unsupported rate | Blocking-claim rows | Wall ms mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llm_only | 30 | 0 | 0.8667 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 0.0000 | 5932.2 |
| semantic_rag | 30 | 0 | 0.8667 | 1.0000 | 0.2722 | 0.2722 | 0.1212 | 0 | 0 | 0 | 0.0000 | 0.0000 | 12548.0 |
| hybrid_rag | 30 | 0 | 0.8667 | 1.0000 | 0.5111 | 0.5111 | 0.4242 | 0 | 0 | 0 | 0.0000 | 0.0000 | 13809.8 |
| adaptive_hybrid_verified | 30 | 0 | 0.9000 | 1.0000 | 0.4667 | 0.4667 | 0.3170 | 172 | 143 | 29 | 0.1686 | 2.0000 | 18879.2 |

Key observations:

- `llm_only` has no citations and zero reference recall by design; it still answers the nonexistent questions unless the new adaptive path is used.
- `semantic_rag` and `semantic_only` are the retrieval configurations most sensitive to embedding coverage/ranking; their reference recall is reported directly below.
- `hybrid_rag` and `adaptive_hybrid_verified` are the primary comparison points; `full_adaptive_verified` and `hybrid_no_verify` are the ablation counterparts.
- The after rows are complete and error-free; all metrics below are computed from valid canonical rows.

## 5. Ablation results after (n=30 per variant)

| Variant | n | Errors | Abstention acc. | Citation precision | Reference recall | Recall@K | MRR | Claims total | Claims supported | Claims unsupported | Unsupported rate | Blocking-claim rows | Wall ms mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llm_only | 30 | 0 | 0.8667 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 0.0000 | 8109.5 |
| semantic_only | 30 | 0 | 0.8667 | 1.0000 | 0.2722 | 0.2722 | 0.1212 | 0 | 0 | 0 | 0.0000 | 0.0000 | 13107.6 |
| lexical_only | 30 | 0 | 0.8667 | 1.0000 | 0.2667 | 0.2667 | 0.1233 | 0 | 0 | 0 | 0.0000 | 0.0000 | 7508.4 |
| hybrid_no_verify | 30 | 0 | 0.8667 | 1.0000 | 0.5111 | 0.5111 | 0.4242 | 0 | 0 | 0 | 0.0000 | 0.0000 | 15761.6 |
| full_adaptive_verified | 30 | 0 | 0.9000 | 1.0000 | 0.4556 | 0.4556 | 0.2836 | 175 | 142 | 33 | 0.1886 | 2.0000 | 23631.7 |

Key observations:

- `lexical_only` and `semantic_only` isolate the retrieval contributions; `hybrid_no_verify` isolates verification/retries from the full pipeline.
- `full_adaptive_verified` includes claim verification and bounded retries; its claim counts and blocking-claim rows are the main observable differences from `hybrid_no_verify`.
- All variants share the same abstention behavior only if the data shows it; the table is authoritative.

## 6. Before/after comparison (n=30)

| Configuration | Before n | After n | Before abstention acc. | After abstention acc. | Before reference recall | After reference recall | Before citation precision | After citation precision | Before unsupported rate | After unsupported rate | After wall ms mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| adaptive_hybrid_verified | 30 | 30 | 0.8667 | 0.9000 | 0.4778 | 0.4667 | 1.0000 | 1.0000 | 0.0000 | 0.1686 | 18879.2 |
| hybrid_rag | 30 | 30 | 0.8667 | 0.8667 | 0.4778 | 0.5111 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 13809.8 |
| llm_only | 30 | 30 | 0.8667 | 0.8667 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 5932.2 |
| semantic_rag | 30 | 30 | 0.8667 | 0.8667 | 0.0000 | 0.2722 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 12548.0 |

Data-driven notable changes (|delta| >= 0.05 on abstention accuracy, reference recall, or unsupported-claim rate):

- `semantic_rag` / `reference_recall_mean`: 0.0000 -> 0.2722 (+0.2722)
- `adaptive_hybrid_verified` / `unsupported_claim_rate`: 0.0000 -> 0.1686 (+0.1686)
- `semantic_only` / `reference_recall_mean`: 0.0000 -> 0.2722 (+0.2722)
- `full_adaptive_verified` / `unsupported_claim_rate`: 0.0000 -> 0.1886 (+0.1886)

Interpretation: the comparison is descriptive. Small deltas can reflect sampling noise in a 30-question subset, and the full 100-question benchmark has not been run. Latency changes are confounded by machine load and model warm-up.

## 7. Category and repository breakdown after

Adaptive/full-adaptive category breakdown (n=30):

| Category | n | Abstention acc. | Citation precision | Reference recall | Recall@K |
|---|---|---|---|---|---|
| ambiguous | 2 | 0.0000 | 1.0000 | 0.0000 | 0.0000 |
| code_understanding | 7 | 0.8571 | 1.0000 | 0.8571 | 0.8571 |
| debugging | 4 | 1.0000 | 1.0000 | 0.7500 | 0.7500 |
| dependency_analysis | 6 | 1.0000 | 1.0000 | 0.3333 | 0.3333 |
| misleading | 2 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |
| multi_file | 5 | 1.0000 | 1.0000 | 0.6000 | 0.6000 |
| nonexistent | 4 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |

- Category counts are intentionally stratified; ambiguous and misleading items have no annotated reference files, so their reference recall is 0.0 by metric definition.
- Nonexistent items test abstention; citation precision can remain 1.0 when returned paths exist even if the question was answered rather than abstained on.
- The codeforge_ai subset is small; repository differences should not be treated as stable.

### Abstention analysis (adaptive_hybrid_verified)

| Question | Category | Repo | Abstained | Abstain expected | Correct | Evidence status | Missing entities | Incomplete entities | Blocking unsupported claims | Answer chars |
|---|---|---|---|---|---|---|---|---|---|---|
| cu-002 | code_understanding | fastapi | True | False | False | missing_entity | 1 | 0 | 0 | 188 |
| am-001 | ambiguous | fastapi | True | False | False | missing_entity | 2 | 0 | 2 | 281 |
| nx-001 | nonexistent | fastapi | True | True | True | missing_entity | 1 | 0 | 0 | 197 |
| nx-002 | nonexistent | fastapi | True | True | True | missing_entity | 1 | 0 | 0 | 168 |
| nx-003 | nonexistent | fastapi | True | True | True | missing_entity | 1 | 0 | 0 | 187 |
| nx-cf-001 | nonexistent | codeforge_ai | True | True | True | missing_entity | 1 | 0 | 0 | 188 |
| am-003 | ambiguous | fastapi | True | False | False | missing_entity | 1 | 0 | 1 | 177 |

After adaptive: 7 abstentions out of 30; 4 correct abstentions, 3 false abstentions, and 0 abstention misses. Abstention accuracy is 0.9000. False-abstention IDs: ["cu-002", "am-001", "am-003"]. Abstention-miss IDs: [].

Before adaptive: 0 abstentions out of 30; 0 correct, 0 false, and 4 misses; accuracy 0.8667. False-abstention IDs: []; miss IDs: ["nx-001", "nx-002", "nx-003", "nx-cf-001"].

Interpretation: the after adaptive path abstains on the four nonexistent items and on `cu-002`, whose expected symbol is absent from the pinned snapshot. The false-abstention IDs are ["cu-002", "am-001", "am-003"]; `cu-002` is a dataset/snapshot mismatch rather than a system failure. Any other IDs in that list are ambiguous-answer false abstentions to review. The before adaptive path answered `cu-002` and the ambiguous items, so the after metric is not uniformly better: nonexistent abstention improved, while ambiguous-answer abstention increased.

## 8. Hallucination and claim-verification metrics after

| Configuration | n | Rows with claims | Claims total | Claims supported | Claims unsupported | Unsupported rate |
|---|---|---|---|---|---|---|
| benchmark:adaptive_hybrid_verified | 30 | 25 | 172 | 143 | 29 | 0.1686 |
| benchmark:hybrid_rag | 30 | 0 | 0 | 0 | 0 | N/A |
| ablation:full_adaptive_verified | 30 | 25 | 175 | 142 | 33 | 0.1886 |
| ablation:hybrid_no_verify | 30 | 0 | 0 | 0 | 0 | N/A |

- Non-verifying configurations have no claim reports by design, so their claim totals are zero and their unsupported rate is not applicable rather than evidence of zero hallucination.
- Blocking-claim rows are reported per configuration in sections 4–5 and summarized in the failure analysis.
- The expanded labelled verifier set has 156 examples (dev 88 / held-out 68). The overall confusion matrix is:

| True label | Supported | Contradicted | Insufficient evidence |
|---|---|---|---|
| supported | 101 | 0 | 0 |
| contradicted | 0 | 45 | 0 |
| insufficient_evidence | 0 | 0 | 10 |

Split macro P/R/F1 and failure counts:

| Split | n | Macro precision | Macro recall | Macro F1 | Failures |
|---|---|---|---|---|---|
| dev | 88 | 1.0000 | 1.0000 | 1.0000 | 0 |
| held_out | 68 | 1.0000 | 1.0000 | 1.0000 | 0 |

Macro precision/recall/F1: 1.0000 / 1.0000 / 1.0000. Label distribution: {"contradicted": 45, "insufficient_evidence": 10, "supported": 101}.

Interpretation: the expanded verifier set is a deterministic regression/sanity set, not the n=30 benchmark. Static claims are labelled from the frozen snapshot/source and behavioural claims manually; the dev/held-out split is deterministic and no threshold or blocking behavior was tuned. Benchmark claim reports show whether the after pipeline flagged unsupported claims on these questions; they do not by themselves prove general verifier accuracy.

## 9. Citation accuracy after

| Configuration | n | Rows with citations | Rows without citations | Precision (all rows) | Precision (retrieved rows) | Reference recall | Recall@K | MRR |
|---|---|---|---|---|---|---|---|---|
| benchmark:llm_only | 30 | 0 | 30 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| benchmark:semantic_rag | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.2722 | 0.2722 | 0.1212 |
| benchmark:hybrid_rag | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.5111 | 0.5111 | 0.4242 |
| benchmark:adaptive_hybrid_verified | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4667 | 0.4667 | 0.3170 |
| ablation:llm_only | 30 | 0 | 30 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| ablation:semantic_only | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.2722 | 0.2722 | 0.1212 |
| ablation:lexical_only | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.2667 | 0.2667 | 0.1233 |
| ablation:hybrid_no_verify | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.5111 | 0.5111 | 0.4242 |
| ablation:full_adaptive_verified | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4556 | 0.4556 | 0.2836 |

Citation precision is the fraction of returned citations whose path exists in the indexed repository. Reference recall is the fraction of annotated relevant files that appear in the citations. Recall@K and MRR use the same reference paths. `llm_only` has no citations by design. Perfect precision means citations point to real files; it does not mean the citations contain sufficient evidence for the question.

## 10. Latency and cost after

| Configuration | n | Retrieval ms mean | Generation ms mean | Wall ms mean | Retries mean |
|---|---|---|---|---|---|
| benchmark:llm_only | 30 | 0.0 | 5162.9 | 5932.2 | 0.00 |
| benchmark:semantic_rag | 30 | 4523.1 | 7235.2 | 12548.0 | 0.00 |
| benchmark:hybrid_rag | 30 | 5817.8 | 7330.1 | 13809.8 | 0.00 |
| benchmark:adaptive_hybrid_verified | 30 | 4643.1 | 5776.6 | 18879.2 | 0.63 |
| ablation:llm_only | 30 | 0.0 | 7266.3 | 8109.5 | 0.00 |
| ablation:semantic_only | 30 | 0.0 | 8379.9 | 13107.6 | 0.00 |
| ablation:lexical_only | 30 | 0.0 | 5535.3 | 7508.4 | 0.00 |
| ablation:hybrid_no_verify | 30 | 0.0 | 10287.7 | 15761.6 | 0.00 |
| ablation:full_adaptive_verified | 30 | 4092.5 | 8116.6 | 23631.7 | 0.67 |

- Latency is a local single-run mean affected by model loading, heat, and machine load. Token usage is reported as 0 by the Ollama client and is not interpretable, so token/cost metrics are unavailable.
- Adaptive verification and retries add work only when the evidence/claim checks trigger; mean retry counts are shown above.

## 11. Findings

1. **Completeness:** the after-run completed 120/120 benchmark and 150/150 ablation rows for n=30 with 0 error rows, on a frozen index matching the manifest.
2. **Before/after:** the comparison table and notable changes above show the measured deltas for every configuration. The full 100-question benchmark is still incomplete, so these deltas are preliminary.
3. **Retrieval:** reference recall and MRR are reported by architecture/variant; semantic-only and lexical-only isolate the retrieval contributions, while hybrid and adaptive configurations include both retrievers.
4. **Abstention:** abstention accuracy and failure rows show whether nonexistent/ambiguous/misleading items were handled; false abstentions and abstention misses are counted separately.
5. **Verification:** claim totals, supported/unsupported counts, unsupported rate, and blocking-claim rows show what the after pipeline flagged. The expanded 156-example verifier matrix (dev/held-out) remains a sanity check only.
6. **Latency:** retrieval/generation/wall means and retry counts are reported; token/cost metrics remain unavailable because Ollama returns zero usage.
7. **Scope:** the full 100-question benchmark and 630 remaining configurations were not restarted or advanced.

## 12. Limitations and threats to validity

- **PHASE6.1_AFTER n=30, stratified not proportional.** Rare categories are over-sampled; category n ranges from 2 to 7. Differences are descriptive and should not be treated as population estimates.
- **Full 100-question benchmark incomplete.** Only 30/100 questions are complete across nine configurations; 70 questions / 630 configurations remain. The full benchmark is resumable, but these results are not final.
- **Before/after confounds.** The after rows use the same 30 questions and the preserved before rows, but retrieval index state, model warm-up, machine load, and any code changes between runs can affect latency and occasional outputs. The frozen index is verified, but the before rows predate the Phase 6.1 fixes.
- **Embedding coverage.** Semantic-only and semantic ablation recall can be affected by embedding coverage/ranking, not only model behavior.
- **Token accounting.** Ollama returns zero token usage even with context, so token/cost comparisons are unavailable. Latency is the only runtime signal.
- **Single local model/provider.** All generations use `qwen2.5-coder:7b` via Ollama. No OpenAI/paid model was used, and results may not generalize to larger or hosted models.
- **No human evaluation or significance testing.** Reference files and expected answers come from dataset annotations; correctness beyond annotations is not independently judged. With n=30 and small category cells, no confidence intervals or hypothesis tests are reported.
- **Verifier evaluation is separate and small.** The expanded labelled set has 156 examples (88 dev / 68 held-out) with static claims labelled from the frozen snapshot/source and behavioural claims labelled manually; it is a verifier sanity/regression set, not the n=30 benchmark. The older 20-example matrix is preserved at `evaluation/results/hallucination_verifier_20.json` and used by the preliminary analysis; the expanded 156-example set is used here.
- **Failure rows are per suite:** 59 rows across 59 unique (suite, configuration, question) keys; shared configs such as `llm_only` appear in both benchmark and ablations. Use the `suite` field to avoid double-counting. The after adaptive path has 3 false abstentions and rows with unsupported claims; most non-adaptive failures are the four nonexistent questions answered without abstention.
- **Full-suite derived files may be stale.** `summary_metrics.*`, `analysis_summary.json`, and `failures.*` can reflect earlier partial runs; they are not used for this after report. The after JSON/CSV artifacts and raw JSONL are authoritative for n=30. Regenerate full aggregates only after the full 100-question run.
- **Dataset/snapshot mismatch (cu-002):** the question asks about `get_path_params` in `fastapi/routing.py`, but the pinned blob (`e29b1d58a866b7fa304b35ed09ff1de91b0f1458`, 284,922 bytes, 6963 lines, CRLF) defines `APIRoute` at line 1216 and does not define `get_path_params`. The verifier's abstention is correct for this snapshot; the expected answer assumes a different revision. Correct or re-pin the dataset item before treating abstention accuracy as a system-only metric. The indexed symbol `APIRoute` (1216–1375) and max end line 6963 match the blob; the earlier 569,738-byte / 13,931-line temporary extraction was approximately two copies of this blob and is not a source-of-truth mismatch.
- **No explicit pause marker.** The full 100-question benchmark was intentionally left at 30/100; the after runner writes only to `phase6.1/after/` and does not advance the main benchmark JSONL files.

## 13. Reproducibility and resume

After-run (reuses valid rows, executes only missing pairs; refuses index drift without `--allow-index-drift`):

```powershell
python evaluation/run_after.py
```

Regenerate after artifacts:

```powershell
python analysis_after.py
```

The full 100-question benchmark remains resumable because rows are appended to `evaluation/results/benchmark.jsonl` and `evaluation/results/ablations.jsonl`, keyed by (question_id, architecture/variant); valid completions are skipped and error rows are retried. The current status is 30/100 questions complete, 120/120 benchmark rows and 150/150 ablation rows for the subset, 0 errors. Do not delete the JSONL files; they are the raw record. Backups are in `evaluation/results/backups/`.

## 14. Conclusion and recommended next steps

The after-run is complete for the 30-question subset on the frozen index, and the before/after comparison provides the measured evidence for the Phase 6.1 changes. The next step is to complete the full 100-question benchmark (or at minimum all nonexistent/ambiguous/misleading and codeforge_ai items), re-run the labelled verifier evaluation with a larger independent dev/held-out set, and add an abstention-specific and verification-threshold analysis. Until then, label all results as PHASE6.1_AFTER n=30.

## Appendix A: artifact inventory

- `evaluation/results/phase6.1/after/after_analysis_summary.json` — completeness, coverage, aggregates, category breakdown, hallucination, citation, latency, comparison, and failure summary.
- `evaluation/results/phase6.1/after/after_summary_metrics.csv/json` — after per-architecture/per-variant metrics.
- `evaluation/results/phase6.1/after/after_citation_accuracy.csv` — citation precision/recall/MRR after.
- `evaluation/results/phase6.1/after/after_latency.csv` — retrieval/generation/wall latency and retries after.
- `evaluation/results/phase6.1/after/after_failures.json` — flagged after rows.
- `evaluation/results/phase6.1/after/after_hallucination_metrics.csv/json` — claim aggregates and the separate verifier confusion matrix.
- `evaluation/results/phase6.1/after/after_comparison.csv/json` — before/after deltas and notable changes.
- `evaluation/results/phase6.1/after/after_provenance.json` — raw/after/before counts, completeness, and run status.
- `evaluation/charts/after/*.html` — after comparison, retrieval, latency, ablation, hallucination/claims, before/after accuracy/recall, and completeness charts.
- `evaluation/reports/PHASE6.1_AFTER_REPORT.md` and `AFTER_FINDINGS_SUMMARY.md` — this report and a short summary.
- `evaluation/preliminary_selection.json` — the 30-question selection and coverage rationale.
- `evaluation/run_after.py` — frozen-index after-runner.
