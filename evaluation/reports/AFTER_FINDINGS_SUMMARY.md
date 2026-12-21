# PHASE6.1 AFTER Findings Summary — n=30

**PHASE6.1 AFTER ONLY (n=30).** The full 100-question benchmark remains incomplete (30/100 questions) and 630 configurations are untouched. These are descriptive before/after results for the stratified subset, not final estimates.

- **Completeness:** after benchmark 120/120 rows; after ablations 150/150 rows; 0 error rows. Before baseline: 120/120 and 150/150.
- **Coverage:** 30 questions — 25 fastapi, 5 codeforge_ai; all 7 categories; 4 abstention-expected nonexistent items.
- **After main benchmark:** hybrid/adaptive values are in `after_summary_metrics.csv`; key metrics include abstention accuracy, citation precision, reference recall, Recall@K, MRR, claim totals, unsupported rate, and wall latency.
- **After ablations:** `lexical_only`, `semantic_only`, `hybrid_no_verify`, and `full_adaptive_verified` are reported alongside the benchmark configurations.
- **Before/after:** see `after_comparison.csv` and the notable-change list in the full report. Deltas are descriptive for n=30.
- **Abstention/verification:** failure counts separate abstention misses, false abstentions, unsupported-claim rows, blocking-claim rows, and error rows.
- **Verifier:** the expanded 156-example matrix (dev/held-out) remains a sanity check; macro P/R/F1 is 1.0000. It is not the n=30 benchmark.
- **Latency:** local single-run means; token usage is reported as 0 by Ollama and is not interpretable.
- **Main limitation:** n=30 stratified sample, small category cells, incomplete full benchmark, before/after confounds, and no significance testing.

Full details: `evaluation/reports/PHASE6.1_AFTER_REPORT.md`.
