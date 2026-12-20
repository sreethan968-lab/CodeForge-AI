# Phase 6.3 Architecture-Specific Claim Verification

Generated from the same fresh saved-answer verification artifact used for
every architecture. Rates are unsupported/contradicted/insufficient claims
divided by claims extracted for that architecture. Rows with no extracted
claims and verification errors are counted separately and are not treated
as zero unsupported claims.

| Architecture | Rows | Verified | No claims | Claims | Supported | Contradicted | Insufficient | Unsupported aggregate | Unsupported rate | Not contradicted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_hybrid_verified | 100 | 87 | 13 | 623 | 535 | 0 | 88 | 88 | 0.141252 | 0.141252 |
| full_adaptive_verified | 100 | 86 | 14 | 635 | 525 | 0 | 110 | 110 | 0.173228 | 0.173228 |
| hybrid_no_verify | 100 | 83 | 17 | 381 | 244 | 17 | 120 | 137 | 0.35958 | 0.314961 |
| hybrid_rag | 100 | 88 | 12 | 388 | 255 | 21 | 112 | 133 | 0.342784 | 0.28866 |
| lexical_only | 100 | 79 | 21 | 191 | 136 | 4 | 51 | 55 | 0.287958 | 0.267016 |
| llm_only | 200 | 141 | 59 | 546 | 285 | 89 | 172 | 261 | 0.478022 | 0.315018 |
| semantic_only | 100 | 88 | 12 | 373 | 220 | 25 | 128 | 153 | 0.410188 | 0.343164 |
| semantic_rag | 100 | 83 | 17 | 381 | 230 | 23 | 128 | 151 | 0.396325 | 0.335958 |

The table is automated claim verification, not human answer correctness.
No human rubric is inferred from these counts.

## Suite / configuration / split detail

| Suite | Architecture | Split | Rows | Verified | No claims | Claims | Contradicted | Insufficient | Unsupported aggregate | Unsupported rate |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| ablations | full_adaptive_verified | development | 80 | 66 | 14 | 497 | 0 | 91 | 91 | 0.183099 |
| ablations | full_adaptive_verified | held_out | 20 | 20 | 0 | 138 | 0 | 19 | 19 | 0.137681 |
| ablations | hybrid_no_verify | development | 80 | 66 | 14 | 322 | 14 | 107 | 121 | 0.375776 |
| ablations | hybrid_no_verify | held_out | 20 | 17 | 3 | 59 | 3 | 13 | 16 | 0.271186 |
| ablations | lexical_only | development | 80 | 61 | 19 | 146 | 1 | 39 | 40 | 0.273973 |
| ablations | lexical_only | held_out | 20 | 18 | 2 | 45 | 3 | 12 | 15 | 0.333333 |
| ablations | llm_only | development | 80 | 52 | 28 | 191 | 32 | 56 | 88 | 0.460733 |
| ablations | llm_only | held_out | 20 | 17 | 3 | 62 | 8 | 21 | 29 | 0.467742 |
| ablations | semantic_only | development | 80 | 70 | 10 | 310 | 24 | 102 | 126 | 0.406452 |
| ablations | semantic_only | held_out | 20 | 18 | 2 | 63 | 1 | 26 | 27 | 0.428571 |
| benchmark | adaptive_hybrid_verified | development | 80 | 67 | 13 | 482 | 0 | 73 | 73 | 0.151452 |
| benchmark | adaptive_hybrid_verified | held_out | 20 | 20 | 0 | 141 | 0 | 15 | 15 | 0.106383 |
| benchmark | hybrid_rag | development | 80 | 69 | 11 | 321 | 17 | 95 | 112 | 0.34891 |
| benchmark | hybrid_rag | held_out | 20 | 19 | 1 | 67 | 4 | 17 | 21 | 0.313433 |
| benchmark | llm_only | development | 80 | 56 | 24 | 212 | 37 | 64 | 101 | 0.476415 |
| benchmark | llm_only | held_out | 20 | 16 | 4 | 81 | 12 | 31 | 43 | 0.530864 |
| benchmark | semantic_rag | development | 80 | 66 | 14 | 296 | 20 | 94 | 114 | 0.385135 |
| benchmark | semantic_rag | held_out | 20 | 17 | 3 | 85 | 3 | 34 | 37 | 0.435294 |
