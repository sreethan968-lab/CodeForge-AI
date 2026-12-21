# Phase 6.3 Paired Statistical Validation

- Resampling unit: question_id; bootstrap iterations: 2000; seed: 20261220; confidence: 95%.
- Comparisons: 110; improvements: 16; degradations: 31; inconclusive: 63.
- Benchmarks were not rerun; this uses the committed 900 Phase 6.2 rows.
- Positive benefit means B is better than A. For higher-is-better metrics, benefit = B - A; for lower-is-better metrics (latency, retries, unsupported rate), benefit = A - B.

## Significant improvements

- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / development / `mrr`: B is better than A; benefit 0.101236 (95% CI 0.033082 to 0.170749); n=80 (ok).
- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / development / `wall_ms`: B is better than A; benefit 4559.82 (95% CI 737.525 to 8955.18); n=80 (ok).
- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / development / `retry_count`: B is better than A; benefit 0.4875 (95% CI 0.3 to 0.675); n=80 (ok).
- full_adaptive_verified vs adaptive_hybrid_verified (A=full_adaptive_verified, B=adaptive_hybrid_verified) / development / `mrr`: B is better than A; benefit 0.04375 (95% CI 0.0125 to 0.080209); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `reference_recall`: B is better than A; benefit 0.175 (95% CI 0.089584 to 0.260472); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `recall_at_k`: B is better than A; benefit 0.175 (95% CI 0.089585 to 0.262499); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `mrr`: B is better than A; benefit 0.298006 (95% CI 0.215858 to 0.383517); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / held_out / `mrr`: B is better than A; benefit 0.17535 (95% CI 0.001639 to 0.373467); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `reference_recall`: B is better than A; benefit 0.502084 (95% CI 0.404114 to 0.606303); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `recall_at_k`: B is better than A; benefit 0.502084 (95% CI 0.400001 to 0.606251); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `mrr`: B is better than A; benefit 0.444494 (95% CI 0.346716 to 0.544801); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `citation_precision`: B is better than A; benefit 1 (95% CI 1 to 1); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `reference_recall`: B is better than A; benefit 0.691665 (95% CI 0.491665 to 0.875); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `recall_at_k`: B is better than A; benefit 0.691665 (95% CI 0.491457 to 0.866665); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `mrr`: B is better than A; benefit 0.562495 (95% CI 0.366665 to 0.74583); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `citation_precision`: B is better than A; benefit 1 (95% CI 1 to 1); n=20 (small_held_out).

## Significant degradations

- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / development / `retrieval_ms`: B is worse than A; benefit -213.41 (95% CI -402.352 to -57.7892); n=80 (ok).
- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / development / `generation_ms`: B is worse than A; benefit -3696.79 (95% CI -5221.3 to -2309.06); n=80 (ok).
- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / held_out / `wall_ms`: B is worse than A; benefit -2606.47 (95% CI -5192.32 to -421.356); n=20 (small_held_out).
- adaptive_hybrid_verified vs hybrid_rag (A=adaptive_hybrid_verified, B=hybrid_rag) / held_out / `generation_ms`: B is worse than A; benefit -3317.71 (95% CI -5896.1 to -1102.91); n=20 (small_held_out).
- full_adaptive_verified vs adaptive_hybrid_verified (A=full_adaptive_verified, B=adaptive_hybrid_verified) / development / `generation_ms`: B is worse than A; benefit -3178.72 (95% CI -4658.85 to -1518.57); n=80 (ok).
- full_adaptive_verified vs adaptive_hybrid_verified (A=full_adaptive_verified, B=adaptive_hybrid_verified) / held_out / `retrieval_ms`: B is worse than A; benefit -726.563 (95% CI -994.979 to -473.95); n=20 (small_held_out).
- full_adaptive_verified vs adaptive_hybrid_verified (A=full_adaptive_verified, B=adaptive_hybrid_verified) / held_out / `generation_ms`: B is worse than A; benefit -4098.56 (95% CI -5607.29 to -2558.19); n=20 (small_held_out).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / development / `wall_ms`: B is worse than A; benefit -4939.15 (95% CI -6004.78 to -3876.28); n=80 (ok).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / development / `retrieval_ms`: B is worse than A; benefit -6410.73 (95% CI -6962.51 to -5840.01); n=80 (ok).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / development / `generation_ms`: B is worse than A; benefit -4918.53 (95% CI -5954.8 to -3870.42); n=80 (ok).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / held_out / `wall_ms`: B is worse than A; benefit -7163.78 (95% CI -9369.8 to -5263.44); n=20 (small_held_out).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / held_out / `retrieval_ms`: B is worse than A; benefit -6999.6 (95% CI -7364.21 to -6416.75); n=20 (small_held_out).
- hybrid_no_verify vs hybrid_rag (A=hybrid_no_verify, B=hybrid_rag) / held_out / `generation_ms`: B is worse than A; benefit -7149.75 (95% CI -9290.05 to -5305.61); n=20 (small_held_out).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / development / `wall_ms`: B is worse than A; benefit -5561.27 (95% CI -6376.65 to -4773.45); n=80 (ok).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / development / `retrieval_ms`: B is worse than A; benefit -5420.29 (95% CI -5911.99 to -4921.69); n=80 (ok).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / development / `generation_ms`: B is worse than A; benefit -5616.66 (95% CI -6400.94 to -4839.65); n=80 (ok).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / held_out / `wall_ms`: B is worse than A; benefit -7226.11 (95% CI -10275.1 to -4741.26); n=20 (small_held_out).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / held_out / `retrieval_ms`: B is worse than A; benefit -6067.03 (95% CI -6424.71 to -5521.09); n=20 (small_held_out).
- semantic_only vs semantic_rag (A=semantic_only, B=semantic_rag) / held_out / `generation_ms`: B is worse than A; benefit -7439.33 (95% CI -10427.6 to -4975.85); n=20 (small_held_out).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `wall_ms`: B is worse than A; benefit -15018.8 (95% CI -16700.3 to -13369.9); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `retrieval_ms`: B is worse than A; benefit -6410.73 (95% CI -6968.64 to -5862.22); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / development / `generation_ms`: B is worse than A; benefit -9438.05 (95% CI -11128.5 to -7833.32); n=80 (ok).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / held_out / `wall_ms`: B is worse than A; benefit -16441.6 (95% CI -20057.7 to -13121); n=20 (small_held_out).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / held_out / `retrieval_ms`: B is worse than A; benefit -6999.6 (95% CI -7365.66 to -6396.25); n=20 (small_held_out).
- lexical_only vs hybrid_rag (A=lexical_only, B=hybrid_rag) / held_out / `generation_ms`: B is worse than A; benefit -10239.4 (95% CI -13785.3 to -6967.7); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `wall_ms`: B is worse than A; benefit -12953.6 (95% CI -14593.7 to -11435.9); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `retrieval_ms`: B is worse than A; benefit -6410.73 (95% CI -6951.2 to -5868.25); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / development / `generation_ms`: B is worse than A; benefit -6619.35 (95% CI -8289.59 to -4956.94); n=80 (ok).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `wall_ms`: B is worse than A; benefit -14951.6 (95% CI -19094.3 to -10585); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `retrieval_ms`: B is worse than A; benefit -6999.6 (95% CI -7369.25 to -6436.3); n=20 (small_held_out).
- benchmark/llm_only vs hybrid_rag (A=llm_only, B=hybrid_rag) / held_out / `generation_ms`: B is worse than A; benefit -8019.71 (95% CI -12281.7 to -3681.54); n=20 (small_held_out).

## Inconclusive / insufficient

- Inconclusive comparisons: 63.
- Insufficient-pair comparisons: 0.
- The full per-comparison table is in `statistical_validation.json`.
- Held-out comparisons use 20 questions and are labeled small_held_out; their intervals are wide.
- Answer correctness is not measured; `abstention_correct` is the existing policy metric.
