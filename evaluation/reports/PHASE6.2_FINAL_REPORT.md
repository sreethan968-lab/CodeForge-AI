# Phase 6.2 Final Report (Consolidated)

- **Generated:** 2026-12-20T07:55:00Z
- **Experiment:** `phase6.2` — complete, 900 / 900 pairs, 100 questions, 9 suite/config rows per question
- **Detailed report:** `evaluation/reports/PHASE6.2_phase6.2_REPORT.md`
- **Machine-readable report:** `evaluation/results/phase6.2/phase62_report.json`
- **Validation:** `evaluation/reports/PHASE6.2_FULL_VALIDATION.md`
- **am-003 investigation:** `evaluation/reports/PHASE6.2_AM003_INVESTIGATION.md`
- **Charts:** `evaluation/reports/PHASE6.2_CHARTS.html`

## 1. Run status and validation

The full run is complete: 900 / 900 pairs, 0 errors, no pause file, no run lock, and a consistent frozen index (live/frozen SHA256 `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`, `allow_drift: false`). The result set contains 400 benchmark rows and 500 ablation rows; every one of the 100 questions has exactly 9 rows (4 benchmark + 5 ablations). Suite-aware keys are 900 unique; within-suite keys are unique. The 100 duplicate `(question_id, architecture)` pairs are the intentional cross-suite `llm_only` baseline, not accidental duplication. The full 900 rows are separate from the preserved pilot (108/108) and pilot-fixed (8/45) outputs.

There are 193 flagged rows: 12 false abstentions, 104 abstention misses, 92 unsupported-claim rows, 12 blocking-claim rows, and 0 errors. The full report's main metrics table, failure analysis, before/after table, and known-issue rows are generated from these canonical rows. The detailed report was regenerated after fixing its nested suite/config table rendering so all 9 suite/config entries show n=100.

## 2. Split reporting: development, held-out, and preliminary

The full run's splits are **80 development questions / 720 rows** and **20 held-out questions / 180 rows**. Held-out is reported separately and was not used for pilot/algorithm tuning. The 30-question preliminary/Phase 6.1-after run is a prior partial run used for before/after comparisons; it is **not** a third split of the 900 rows and is not mixed into the full totals.

| Scope | Questions | Rows | Errors | Abstained | Abstention accuracy | Reference recall | Unsupported claim rate | Correct answers | Abstention misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full development | 80 | 720 | 0 | 34 | 0.851 (0.825–0.878) | 0.332 (0.299–0.367) | 0.186 (0.157–0.213) | 591 | 95 |
| Full held-out | 20 | 180 | 0 | 0 | 0.950 (0.917–0.978) | 0.471 (0.400–0.539) | 0.122 (0.058–0.190) | 171 | 9 |
| Preliminary n=30 (separate) | 30 | 30 per config | — | — | see before/after | see before/after | see before/after | — | — |

The full development rows include 12 false abstentions, 22 correct abstentions, and 95 abstention misses. The full held-out rows include 9 abstention misses and 171 correct answers; the system did not abstain on any held-out row. The held-out unsupported-claim rate is lower than development (0.122 vs 0.186), and held-out recall is higher (0.471 vs 0.332), but these are descriptive split differences, not significance tests.

The preliminary n=30 before/after results (Phase 6.1 after vs the earlier baseline) are in the detailed report's section 6. For the adaptive configuration, abstention accuracy moved 0.900 → 1.000, recall 0.467 → 0.494, unsupported rate 0.149 → 0.125, mean wall time 18,879 → 26,411 ms, and retry rate 0.633 → 0.467. For full_adaptive_verified, abstention accuracy moved 0.900 → 0.967, recall 0.456 → 0.494, and unsupported rate 0.154 → 0.125. These n=30 comparisons are descriptive and cover common pairs only.

## 3. Architecture and ablation comparison

The detailed report's section 3 table contains all 9 suite/config entries with n=100, confidence intervals, and wall/retry data. Key comparisons:

- **Adaptive family:** `benchmark/adaptive_hybrid_verified` has 0.540 recall, 0.920 abstention accuracy, and 0.159 unsupported rate; `ablations/full_adaptive_verified` has 0.550 recall, 0.900 abstention accuracy, and 0.186 unsupported rate. The full_adaptive ablation has slightly higher recall but more retry rows/wall time in this run.
- **Hybrid/semantic retrieval:** `benchmark/hybrid_rag` and `ablations/hybrid_no_verify` both have 0.540 recall and 1.000 citation precision; `hybrid_no_verify` does not run claim verification, so its unsupported rate is N/A. `benchmark/semantic_rag` and `ablations/semantic_only` both have 0.345 recall and 1.000 citation precision.
- **Lexical/LLM-only:** `ablations/lexical_only` has 0.380 recall; `benchmark/llm_only` and `ablations/llm_only` have 0.000 recall and 0.000 citation precision because they perform no retrieval/citation. Both llm_only entries abstain on 0 rows and have N/A claim rates.
- **Trade-offs:** adaptive/full_adaptive improve abstention behavior and recall over lexical/LLM-only, at higher latency and retry counts. Hybrid/semantic variants improve recall over lexical/LLM-only with strong citation precision. Claim verification reduces unsupported claims where it runs, but adds generation/verification latency; `hybrid_no_verify` and the no-claim ablations show N/A unsupported rates rather than zero risk. No single architecture dominates every metric; the choice depends on whether abstention/recall, citation precision, latency, or claim verification is the priority.

## 4. am-003

`am-003` is an open-ended, ambiguous item with empty `relevant_files`. Its adaptive/full_adaptive rows retrieved the bigger-applications documentation and `docs_src/bigger_applications/app/main.py`, answered correctly, and have sufficient evidence with no missing/blocking entities. Full_adaptive has 5/5 supported claims; adaptive has 5 supported and 1 non-blocking insufficient claim. The 0.0 recall is a reference/metric gap, not an abstention or retrieval failure. The full investigation and source paths are in `PHASE6.2_AM003_INVESTIGATION.md`. No held-out answer or result was modified; `am-003` is a development item.

## 5. Charts

`PHASE6.2_CHARTS.html` is a self-contained chart report with:

1. Reference recall by suite/config (all 9 entries).
2. Citation precision and unsupported-claim rate where claim verification runs, with N/A for no-claim configurations.
3. Abstention accuracy by suite/config.
4. Development vs held-out metrics, with the preliminary n=30 shown separately as a prior partial run.

## 6. Limitations and reproducibility

- Bootstrap 95% intervals use 800 row resamples (seed 20261220); paired before/after uses 600 question-ID resamples. Intervals quantify sampling uncertainty, not distribution shift or human judgment.
- The full run is n=100 questions / 900 rows; the preliminary is n=30 and is reported separately.
- Ollama reports zero token usage, so token/cost metrics are unavailable; use latency/context_chars.
- Claim verification is deterministic/snapshot-based; the 156-example labelled verifier set is a regression/sanity set, not a production accuracy estimate.
- The frozen index was used for the full run; the live database was identical to the frozen copy at completion. The report generator's nested suite/config table was fixed and regenerated; all 9 entries now appear with n=100.
- No push, merge, or deploy was performed. No held-out answers were modified to improve scores.