# PHASE 6.2 Findings Summary — phase6.2

**COMPLETE** · 900 / 900 pairs (1.0000) · 900 rows · 100 questions.
Complete: true. Generated: 2026-12-20T09:57:50Z.

- Adaptive abstention: P 0.647 · R 0.786 · F1 0.710.
- Overall reference recall 0.360 (0.329 to 0.390); unsupported claim rate 0.173 (0.147 to 0.200).
- Failures: 193 flagged rows (12 false abstentions, 104 misses, 92 unsupported-claim rows, 0 errors).
- Before/after paired comparisons: 58 table rows (see the full report).
- Known issues: cu-002 versioned correction; am-001 and am-003 are open-ended items with empty reference paths (0.0 recall is a reference gap, not abstention); re-export/`__init__.py` verifier fixes; adaptive retry citation merge. See the full report and dashboard.
- Limitations: incomplete/partial state is labeled; bootstrap CIs; n=100 with 80 dev/20 held-out; no human/significance testing; Ollama token usage is zero; full run must complete before final claims.

Full report: `C:\Users\sreet\CodeForge-AI\evaluation\reports\PHASE6.2_phase6.2_REPORT.md`. JSON: `evaluation\results\phase6.2\phase62_report.json`.
