# PRELIMINARY Research Evaluation Report — n=30

> **PRELIMINARY RESULTS ONLY (n=30).** This report covers a stratified 30-question subset of the 100-question benchmark. The full 100-question benchmark is incomplete (30/100 questions) and remains resumable. These numbers are descriptive preliminary evidence, not final estimates.

- **Generated:** 2026-12-19T20:40:29Z
- **Branch:** `feature/research-upgrade`
- **Model / provider:** `qwen2.5-coder:7b` via local Ollama
- **Questions:** 30 (25 fastapi, 5 codeforge_ai)
- **Configurations:** 4 benchmark architectures + 5 ablation variants = 9
- **Completeness:** benchmark 120/120 valid rows; ablations 150/150 valid rows; error rows 0
- **Raw results:** `evaluation/results/benchmark.jsonl` (120 total rows), `evaluation/results/ablations.jsonl` (151 total rows)
- **Backups:** `evaluation/results/backups/` preserves the pre-run 20-question state, the 25-question HEAD benchmark, and derived files
- **Full benchmark status:** 30/100 questions complete; 70 questions / 630 configurations remain and are resumable

## 1. Executive summary

The preliminary 30-question run shows a consistent retrieval advantage for hybrid retrieval over semantic-only and LLM-only answering, with perfect citation precision for every configuration that retrieved evidence. All four nonexistent questions were answered rather than abstained on in every configuration, producing abstention accuracy of 26/30 (0.8667) and no false abstentions. Claim verification reported 130/130 supported claims for the benchmark adaptive configuration and 126/126 for the ablated full adaptive configuration, with zero unsupported claims in this subset. The separate 20-example verifier confusion matrix is perfect (macro P/R/F1 = 1.0), but that is a fixed labeled sanity set, not the n=30 benchmark.

These findings are preliminary: the sample is stratified for category/repository coverage rather than proportional, several categories have only 2–7 questions, and the full 100-question benchmark has not been run. No statistical significance tests are claimed.

## 2. Question and configuration design

The 30-question selection is a stratified coverage sample: all 7 categories, both repositories, 4 of 14 nonexistent abstention items, 2 of 4 ambiguous items, 2 of 4 misleading items, and 5 of 19 codeforge_ai items. The first 20 completed fastapi questions were reused; the remaining 10 fill repository and category coverage. This design intentionally over-samples rare categories to guarantee coverage, so category counts are not proportional to the full dataset.

| Category | Questions | fastapi | codeforge_ai | Abstain expected |
|---|---|---|---|---|
| ambiguous | 2 | 2 | 0 | 0 |
| code_understanding | 7 | 5 | 2 | 0 |
| debugging | 4 | 4 | 0 | 0 |
| dependency_analysis | 6 | 5 | 1 | 0 |
| misleading | 2 | 2 | 0 | 0 |
| multi_file | 5 | 4 | 1 | 0 |
| nonexistent | 4 | 3 | 1 | 4 |

The nine configurations are:

- **Benchmark:** `llm_only` (no retrieval), `semantic_rag` (embedding retrieval only), `hybrid_rag` (lexical + semantic retrieval), and `adaptive_hybrid_verified` (hybrid retrieval, synthesis, claim verification, bounded retries).
- **Ablations:** `llm_only`, `semantic_only`, `lexical_only`, `hybrid_no_verify` (hybrid retrieval + synthesis, no verification/retries), and `full_adaptive_verified` (full pipeline).

Each question is executed against its own repository snapshot. The initial partial run used a single repository for all questions, which produced invalid codeforge_ai rows and old-schema rows without citations; those rows were archived and are not reused. The corrected per-question routing was used for every missing experiment in this preliminary subset.

## 3. Completeness and data provenance

| Suite | Expected rows | Complete rows | Missing pairs | Raw rows | Error rows |
|---|---|---|---|---|---|
| Benchmark (4 configs) | 120 | 120 | 0 | 120 | 0 |
| Ablations (5 configs) | 150 | 150 | 0 | 151 | 0 |

All 120 benchmark rows and 150 ablation rows for the 30 questions are valid, with 0 error rows. The raw ablation JSONL has 151 rows because one superseded empty-answer `llm_only` row for mf-002 was retained and replaced by a retry; canonical analysis uses the latest valid row per (question_id, configuration). The full benchmark has 120/400 benchmark rows and 150/500 ablation rows; the remaining 70 questions and 630 configurations are untouched and resumable. Existing valid rows were reused; only missing (question_id, configuration) pairs were executed. No raw result rows were deleted. Preservation, the mf-002 retry, and the archived HEAD rows are recorded in `evaluation/results/preliminary_provenance.json`; the pre-run 20-question working state and the 25-question HEAD benchmark are preserved under `evaluation/results/backups/`; the HEAD codeforge_ai/nx-003 rows were invalid under the old single-repository routing and are not used in the preliminary metrics.

## 4. Main benchmark results (n=30 per architecture)

| Architecture | n | Errors | Abstention acc. | Citation precision | Reference recall | Recall@K | MRR | Claims total | Claims supported | Claims unsupported | Unsupported rate | Wall ms mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llm_only | 30 | 0 | 0.8667 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 8554.6 |
| semantic_rag | 30 | 0 | 0.8667 | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 8361.3 |
| hybrid_rag | 30 | 0 | 0.8667 | 1.0000 | 0.4778 | 0.4778 | 0.3747 | 0 | 0 | 0 | 0.0000 | 19245.1 |
| adaptive_hybrid_verified | 30 | 0 | 0.8667 | 1.0000 | 0.4778 | 0.4778 | 0.3747 | 130 | 130 | 0 | 0.0000 | 20814.4 |

Key observations:

- `llm_only` has no citations and zero reference recall by design; its abstention accuracy is still 0.8667 because it answers the four nonexistent questions.
- `semantic_rag` returns citations with perfect precision but zero reference recall in this subset. This is consistent with the documented partial fastapi embedding coverage and indicates that semantic-only ranking did not retrieve the annotated reference files.
- `hybrid_rag` and `adaptive_hybrid_verified` both reach reference recall 0.4778, Recall@K 0.4778, and MRR 0.3747, with citation precision 1.0. The adaptive configuration adds claim verification and retries but, in this subset, has the same retrieval/citation/recall scores as hybrid.
- The adaptive configuration produced 130 claims, all supported, with 0 unsupported. The four abstention misses are the four nonexistent questions; no answerable question was falsely abstained on.

## 5. Ablation results (n=30 per variant)

| Variant | n | Errors | Abstention acc. | Citation precision | Reference recall | Recall@K | MRR | Claims total | Claims supported | Claims unsupported | Unsupported rate | Wall ms mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llm_only | 30 | 0 | 0.8667 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 5961.9 |
| semantic_only | 30 | 0 | 0.8667 | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 | 0 | 0.0000 | 8107.0 |
| lexical_only | 30 | 0 | 0.8667 | 1.0000 | 0.2667 | 0.2667 | 0.1233 | 0 | 0 | 0 | 0.0000 | 14958.4 |
| hybrid_no_verify | 30 | 0 | 0.8667 | 1.0000 | 0.4778 | 0.4778 | 0.3747 | 0 | 0 | 0 | 0.0000 | 18170.7 |
| full_adaptive_verified | 30 | 0 | 0.8667 | 1.0000 | 0.4778 | 0.4778 | 0.3747 | 126 | 126 | 0 | 0.0000 | 18414.2 |

Key observations:

- `lexical_only` reaches reference recall 0.2667 and MRR 0.1233, below hybrid (0.4778 / 0.3747) but above semantic-only (0.0 / 0.0).
- `semantic_only` has perfect citation precision but zero reference recall; `hybrid_no_verify` and `full_adaptive_verified` both reach 0.4778 reference recall and 1.0 citation precision.
- `full_adaptive_verified` produced 126 claims, all supported, with 0 unsupported. Its retrieval/citation/recall metrics are identical to `hybrid_no_verify` in this subset; the observable difference is the verification claim set and latency, not a retrieval/accuracy change.
- All variants share the same 26/30 abstention accuracy because all four nonexistent questions were answered in every configuration.

## 6. Category and repository breakdown

Adaptive/full-adaptive category breakdown (n=30):

| Category | n | Abstention acc. | Citation precision | Reference recall | Recall@K |
|---|---|---|---|---|---|
| ambiguous | 2 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |
| code_understanding | 7 | 1.0000 | 1.0000 | 0.8571 | 0.8571 |
| debugging | 4 | 1.0000 | 1.0000 | 0.7500 | 0.7500 |
| dependency_analysis | 6 | 1.0000 | 1.0000 | 0.5000 | 0.5000 |
| misleading | 2 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |
| multi_file | 5 | 1.0000 | 1.0000 | 0.4667 | 0.4667 |
| nonexistent | 4 | 0.0000 | 1.0000 | 0.0000 | 0.0000 |

- Code understanding (n=7) has the strongest reference recall (0.857), followed by debugging (n=4, 0.750) and dependency analysis (n=6, 0.500).
- Multi-file reasoning (n=5) is 0.467; ambiguous (n=2) and misleading (n=2) have no annotated reference files, so their 0.000 reference recall is by metric definition, not a retrieval failure.
- Nonexistent (n=4) has 0.000 abstention accuracy: all four were answered. Citation precision remains 1.0 because the returned paths exist, even though they are not the annotated reference (there is none).
- The codeforge_ai subset (n=5) has adaptive reference recall 0.5333 versus 0.4667 for fastapi (n=25). This difference is based on only five questions and is not a reliable repository comparison.

## 7. Hallucination and claim-verification metrics

| Configuration | n | Rows with claims | Claims total | Claims supported | Claims unsupported | Unsupported rate |
|---|---|---|---|---|---|---|
| benchmark:adaptive_hybrid_verified | 30 | 30 | 130 | 130 | 0 | 0.0000 |
| benchmark:hybrid_rag | 30 | 0 | 0 | 0 | 0 | N/A |
| ablation:full_adaptive_verified | 30 | 30 | 126 | 126 | 0 | 0.0000 |
| ablation:hybrid_no_verify | 30 | 0 | 0 | 0 | 0 | N/A |

- Benchmark adaptive: 130 claims, 130 supported, 0 unsupported (rate 0.0000).
- Ablation full adaptive: 126 claims, 126 supported, 0 unsupported (rate 0.0000).
- Non-verifying configurations have no claim reports by design, so their claim totals are zero and their unsupported rate is not applicable rather than evidence of zero hallucination.
- The separate verifier confusion matrix (20 labeled examples) is:

| True label | Supported | Contradicted | Insufficient evidence |
|---|---|---|---|
| supported | 12 | 0 | 0 |
| contradicted | 0 | 5 | 0 |
| insufficient_evidence | 0 | 0 | 3 |

Macro precision/recall/F1: 1.0000 / 1.0000 / 1.0000. Label distribution: {"contradicted": 5, "insufficient_evidence": 3, "supported": 12}.

Interpretation: in the n=30 benchmark subset, claim verification did not flag any unsupported claims, including answers to nonexistent entities. Those answers contained claims that were supported by retrieved analogous code, so the verifier did not trigger abstention. The separate 20-example verifier set is perfect, but it is a small fixed sanity set and is not evidence that the verifier would catch all real-world unsupported claims.

## 8. Citation accuracy

| Configuration | n | Rows with citations | Rows without citations | Precision (all rows) | Precision (retrieved rows) | Reference recall | Recall@K | MRR |
|---|---|---|---|---|---|---|---|---|
| benchmark:llm_only | 30 | 0 | 30 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| benchmark:semantic_rag | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0.0000 |
| benchmark:hybrid_rag | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4778 | 0.4778 | 0.3747 |
| benchmark:adaptive_hybrid_verified | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4778 | 0.4778 | 0.3747 |
| ablation:llm_only | 30 | 0 | 30 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| ablation:semantic_only | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0.0000 |
| ablation:lexical_only | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.2667 | 0.2667 | 0.1233 |
| ablation:hybrid_no_verify | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4778 | 0.4778 | 0.3747 |
| ablation:full_adaptive_verified | 30 | 30 | 0 | 1.0000 | 1.0000 | 0.4778 | 0.4778 | 0.3747 |

Citation precision is the fraction of returned citations whose path exists in the indexed repository. Reference recall is the fraction of annotated relevant files that appear in the citations. Recall@K and MRR use the same reference paths. `llm_only` has no citations by design, so its all-row precision is 0.0 and its retrieved-row precision is not applicable. All retrieval configurations have perfect citation precision (1.0) in this subset, but reference recall varies widely: hybrid/adaptive 0.4778, lexical 0.2667, semantic 0.0. Perfect precision means citations point to real files; it does not mean the citations contain sufficient evidence for the question.

## 9. Latency and cost

| Configuration | n | Retrieval ms mean | Generation ms mean | Wall ms mean | Retrieval p95 | Generation p95 | Wall p95 | Retries mean |
|---|---|---|---|---|---|---|---|---|
| benchmark:llm_only | 30 | 0.0 | 8047.0 | 8554.6 | 0.0 | 22008.7 | 22580.9 | 0.00 |
| benchmark:semantic_rag | 30 | 1434.9 | 6438.1 | 8361.3 | 2391.6 | 25456.9 | 28681.7 | 0.00 |
| benchmark:hybrid_rag | 30 | 11060.9 | 7704.6 | 19245.1 | 16702.6 | 30597.0 | 48014.0 | 0.00 |
| benchmark:adaptive_hybrid_verified | 30 | 11509.3 | 7473.3 | 20814.4 | 17511.0 | 33494.9 | 50969.1 | 0.00 |
| ablation:llm_only | 30 | 0.0 | 5505.9 | 5961.9 | 0.0 | 19403.1 | 19885.5 | 0.00 |
| ablation:semantic_only | 30 | 0.0 | 5819.7 | 8107.0 | 0.0 | 26893.6 | 28759.2 | 0.00 |
| ablation:lexical_only | 30 | 0.0 | 6192.9 | 14958.4 | 0.0 | 23328.8 | 35745.5 | 0.00 |
| ablation:hybrid_no_verify | 30 | 0.0 | 6205.7 | 18170.7 | 0.0 | 16531.2 | 33922.0 | 0.00 |
| ablation:full_adaptive_verified | 30 | 11226.1 | 5666.6 | 18414.2 | 17336.2 | 16082.9 | 32824.2 | 0.00 |

- LLM-only generation averages about 8.0 s per question in the benchmark and 5.5 s in the ablation, with no retrieval.
- Hybrid/adaptive retrieval averages roughly 11–12 s, generation roughly 6–8 s, and wall time roughly 18–20 s; adaptive adds verification work (retry_count_mean was 0.00 in this subset).
- Ablation synthesis variants report zero retrieval time by construction because their harnesses measure only synthesis; their generation/wall times are the relevant latency comparisons.
- Ollama returns zero token usage even when context is provided, so input/output/total token counts and token-cost metrics are not available from these runs. Latency is a local single-run mean and is affected by model loading, heat, and machine load; no confidence intervals or significance tests are reported.

## 10. Findings

1. **Hybrid retrieval improves grounded recall in this subset.** Hybrid/adaptive reach 0.4778 reference recall and 0.3747 MRR, versus 0.0 for semantic-only/LLM-only and 0.2667/0.1233 for lexical-only.
2. **Citations are valid but not always sufficient.** All retrieval configurations have 1.0 citation precision, yet reference recall ranges from 0.0 to 0.4778. Precision alone is not a quality signal.
3. **Abstention fails on every nonexistent question in every configuration.** The four nx-* questions were answered, yielding 26/30 abstention accuracy and zero false abstentions. This is the strongest preliminary signal that the current abstention/verification path needs work.
4. **Claim verification did not flag the nonexistent-entity answers.** 130/130 and 126/126 claims were supported, with zero unsupported claims. The answers apparently made claims supported by analogous retrieved code, so verification alone did not trigger abstention.
5. **Verification and adaptive retries did not change retrieval/citation/recall metrics in this subset.** Full adaptive matches hybrid_no_verify on recall/precision; the observable differences are claim reporting and latency. This may be a small-n/ceiling effect rather than evidence that verification is useless.
6. **Codeforge_ai results are directionally similar but based on five questions.** Adaptive reference recall is 0.5333 for codeforge_ai versus 0.4667 for fastapi; this is not a stable repository comparison.
7. **The run is complete for the 30-question subset and error-free.** All canonical 120 benchmark and 150 ablation rows are valid, with 0 errors; one superseded empty-answer ablation row is retained in raw JSONL for audit.

## 11. Limitations and threats to validity

- **Preliminary n=30, stratified not proportional.** Rare categories are over-sampled; category n ranges from 2 to 7. Differences are descriptive and should not be treated as population estimates.
- **Full 100-question benchmark incomplete.** Only 30/100 questions are complete across nine configurations; 70 questions / 630 configurations remain. The full benchmark is resumable, but these results are not final.
- **Embedding coverage.** fastapi embeddings were partial in the indexed workspace (roughly 900 chunks at last check). Semantic-only zero recall may reflect embedding coverage/index state as well as ranking/model behavior. Re-indexing and rerunning semantic/hybrid/adaptive rows would isolate this.
- **Token accounting.** Ollama returns zero token usage even with context, so token/cost comparisons are unavailable. Latency is the only runtime signal and is confounded by machine/load conditions.
- **Single local model/provider.** All generations use `qwen2.5-coder:7b` via Ollama. No OpenAI/paid model was used, and results may not generalize to larger or hosted models.
- **No human evaluation or significance testing.** Reference files and expected answers come from the dataset annotations; correctness beyond annotations is not independently judged. With n=30 and small category cells, no confidence intervals or hypothesis tests are reported.
- **Verifier evaluation is separate and small.** The 20-example confusion matrix is a fixed sanity set; its perfect score should not be generalized. The benchmark claim reports show zero unsupported claims, which may reflect conservative verification, supported analogous claims, or dataset characteristics.
- **Full-suite derived files may be stale.** `summary_metrics.*`, `analysis_summary.json`, and `failures.*` can reflect earlier partial runs; they are not used for this preliminary report. The preliminary JSON/CSV artifacts and raw JSONL are authoritative for n=30. Regenerate full aggregates only after the full 100-question run.
- **Archived invalid rows.** The initial partial run used one repository for all questions and produced invalid codeforge_ai rows; old-schema nx-003 rows lacked citations. Those rows are preserved in backups but excluded from the preliminary metrics. The prior 260/60-row aggregate summary is stale and was not used; current raw JSONL is authoritative for the 30-question subset.

## 12. Reproducibility and resume

Run the preliminary subset (reuses valid rows, executes only missing pairs):

```powershell
python evaluation/preliminary.py
```

Run or resume the full 100-question benchmark (both repositories, all configurations; skips valid rows and retries errors):

```powershell
python evaluation/benchmark.py
python evaluation/ablations.py
```

Regenerate preliminary artifacts:

```powershell
python analysis_preliminary.py
```

The full benchmark remains resumable because rows are appended to `evaluation/results/benchmark.jsonl` and `evaluation/results/ablations.jsonl`, keyed by (question_id, architecture/variant); valid completions are skipped and error rows are retried. The current status is 30/100 questions complete, 120/120 benchmark rows and 150/150 ablation rows for the subset, 0 errors. Do not delete the JSONL files; they are the raw record. Backups are in `evaluation/results/backups/`.

## 13. Conclusion and recommended next steps

Preliminary evidence supports hybrid retrieval plus claim verification for grounded, precisely cited answers, but it does not support a claim that the system abstains correctly on nonexistent entities: all four such questions were answered in every configuration, and verification reported all claims as supported. The next step is to complete the full 100-question benchmark (or at minimum all nonexistent/ambiguous/misleading and codeforge_ai items), re-index fastapi embeddings if the semantic-only gap is coverage-related, and add an abstention-specific analysis and verification-threshold study. Until then, label all results as preliminary n=30.

## Appendix A: artifact inventory

- `evaluation/results/preliminary_analysis_summary.json` — completeness, coverage, aggregates, category breakdown, hallucination, citation, latency, failure summary.
- `evaluation/results/preliminary_summary_metrics.csv/json` — per-architecture/per-variant metrics.
- `evaluation/results/preliminary_citation_accuracy.csv` — citation precision/recall/MRR by configuration.
- `evaluation/results/preliminary_latency.csv` — retrieval/generation/wall latency and retries by configuration.
- `evaluation/results/preliminary_hallucination_metrics.csv/json` — claim aggregates and the separate verifier confusion matrix.
- `evaluation/results/preliminary_failures.json` — flagged rows (abstention misses, unsupported claims, errors).
- `evaluation/results/preliminary_provenance.json` — preserved raw rows, the mf-002 retry, archived HEAD rows, and full-benchmark resume status.
- `evaluation/charts/preliminary/*.html` — preliminary comparison, retrieval, latency, ablation, hallucination/claims, coverage, and completeness charts.
- `evaluation/reports/PRELIMINARY_FINDINGS_SUMMARY.md` — short executive summary.
- `evaluation/preliminary_selection.json` — the 30-question selection and coverage rationale.
- `evaluation/preliminary.py` — resumable subset runner.

## Appendix B: exact failure summary

| Metric | Value |
|---|---|
| Total flagged rows | 36 |
| Abstention misses | 36 |
| Rows with unsupported claims | 0 |
| Error rows | 0 |
| By configuration | {"adaptive_hybrid_verified": 4, "full_adaptive_verified": 4, "hybrid_no_verify": 4, "hybrid_rag": 4, "lexical_only": 4, "llm_only": 8, "semantic_only": 4, "semantic_rag": 4} |

The flagged rows are expected abstention misses on the four nonexistent questions across nine configurations; there are no error rows and no unsupported-claim rows in the preliminary subset.
