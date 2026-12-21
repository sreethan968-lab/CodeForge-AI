# PRELIMINARY Findings Summary — n=30

**PRELIMINARY ONLY (n=30).** The full 100-question benchmark is incomplete (30/100 questions) and remains resumable. These are descriptive results, not final estimates.

- **Completeness:** benchmark 120/120 rows; ablations 150/150 rows; 0 error rows.
- **Coverage:** 30 questions — 25 fastapi, 5 codeforge_ai; all 7 categories; 4 abstention-expected nonexistent items.
- **Main benchmark:** hybrid/adaptive reference recall 0.4778, MRR 0.3747, citation precision 1.0; semantic-only/LLM-only recall 0.0; lexical-only recall 0.2667.
- **Abstention:** 26/30 (0.8667) for every configuration; 4/4 nonexistent questions answered; 0 false abstentions.
- **Claims:** adaptive 130/130 supported, 0 unsupported; full adaptive 126/126 supported, 0 unsupported. Separate 20-example verifier matrix: macro P/R/F1 1.0.
- **Latency:** LLM-only generation ~8.0 s mean; hybrid/adaptive retrieval ~11–12 s, generation ~6–8 s, wall ~18–20 s. Token usage is reported as 0 by the Ollama client and is not interpretable.
- **Main limitation:** n=30 stratified coverage sample, small category cells, partial fastapi embeddings, incomplete full benchmark, and no significance testing.

Full details: `evaluation/reports/PRELIMINARY_RESEARCH_REPORT.md`.
