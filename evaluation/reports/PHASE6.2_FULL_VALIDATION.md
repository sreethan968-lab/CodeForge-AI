# Phase 6.2 Full Run Validation

- **Experiment:** `phase6.2` (full 100-question / 9-configuration run)
- **Status:** complete, 900 / 900 pairs, 0 error rows, no pause file, no run lock
- **Generated:** 2026-12-20T07:50:00Z (validation after run completion)
- **Result files:** `benchmark.jsonl` (400 rows), `ablations.jsonl` (500 rows), `manifest.json`, `run_status.json`
- **Errors file:** `errors.jsonl` is absent, consistent with 0 error rows

## Coverage and duplicates

- **Rows:** 900 total = 400 benchmark + 500 ablations.
- **Questions:** 100; every question has exactly 9 rows (4 benchmark + 5 ablation configurations).
- **Suite-aware keys:** 900 unique `(suite, question_id, architecture)` keys; 0 duplicates.
- **Within-suite keys:** benchmark 400 unique, ablations 500 unique; 0 duplicates.
- **Question + architecture keys:** 800 unique, with 100 intentional cross-suite `llm_only` rows (the same baseline appears once in benchmark and once in ablations). This is the documented 9-configuration design, not accidental duplication.
- **Splits:** 720 development rows / 80 questions and 180 held-out rows / 20 questions. Held-out is reported separately.

## Error and field checks

- Error rows: 0. Required fields (`question_id`, `architecture`, `error`, `abstained`, `split`, `experiment_version`, `evidence`) are present on all 900 rows.
- Claim totals: `claims_supported + claims_unsupported == claims_total` on every row with claims; 0 mismatches.
- Blocking rows: 12 rows with blocking unsupported claims.
- Abstention: 34 abstained rows, 126 `abstain_expected`, 784 `abstention_correct`; counts are internally consistent.
- `cu-002`: 9 rows carry the versioned correction `cu-002-snapshot-2026-12-19`; all rows have `experiment_version = phase6.2`.
- Evidence payloads: 900 / 900 rows have a nonempty `evidence` object.
- Citations: 700 / 900 rows have citations. The 200 rows without citations are `llm_only`, which by design performs no retrieval/citation.
- Retrieval traces: 200 / 900 rows have traces. These are the adaptive/full_adaptive rows; the other configurations do not emit a retrieval trace in the row schema.
- The report aggregate labels `rows_with_evidence = 700` because its `has_evidence` definition is citation-bearing evidence. Raw `evidence` is present for all 900 rows; this is a metric-label definition, not missing evidence.

## Frozen-index consistency

- Live `workspace/codeforge.db` SHA256: `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`
- Frozen `workspace/codeforge_phase6.1_frozen.db` SHA256: same hash
- Manifest/status `frozen_index.ok`: true; `allow_drift`: false; live/source/copy hashes all match
- Frozen manifest: `evaluation/results/phase6.1/index_frozen_manifest.json`
- No lock or pause file remains; the run completed and the background runner exited.

## Known issues and failures

- 193 flagged rows: 12 false abstentions, 104 abstention misses, 92 unsupported-claim rows, 12 blocking-claim rows, 0 errors.
- `am-003` has `reference_recall = 0.0` for both adaptive configurations. Investigation: the dataset item is ambiguous with `relevant_files: []` and an open expected answer; the rows retrieved the bigger-applications documentation and source examples, answered correctly, and have sufficient evidence. The 0.0 recall is a reference/metric gap (no reference paths), not an abstention or retrieval failure. See `PHASE6.2_AM003_INVESTIGATION.md`.
- The pilot (108/108) and pilot-fixed (8/45) directories remain preserved and were not mixed into the full 900 rows or deleted.

## Conclusion

The full 900-row result set is complete and valid for final reporting: no errors, no missing question/config rows, no accidental duplicates, and a consistent frozen index. The only duplicate `(question_id, architecture)` pairs are the intentional cross-suite `llm_only` baseline. The full report, findings summary, split/comparison addendum, and charts are generated from these rows.