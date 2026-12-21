# Phase 6.3 Dataset Quality

- Questions: 100; rows: 900 (400 benchmark + 500 ablation).
- Corrections: 1 (cu-002); version 1.0.0. cu-002 remains versioned and historical rows are preserved.

## Counts

| Category | Questions |
|---|---:|
| ambiguous | 4 |
| applicable_retrieval | 72 |
| concise_expected_answer | 50 |
| empty_reference_files | 22 |
| incomplete_ground_truth | 14 |
| missing_pinned_files | 6 |
| nonexistent_symbol | 14 |

## Applicable versus quality-flagged retrieval metrics

| Scope | Rows | Questions | Ref. recall | Recall@K | MRR | Cit. precision | Cit. coverage | Abs. accuracy | Unsupp. claim rate | Wall ms | Mean retries |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Applicable retrieval | 648 | 72 | 0.486368 | 0.480195 | 0.323023 | 0.777778 | 0.777778 | 0.984568 | 0.031685 | 18977.286923 | 0.058642 |
| Quality-flagged | 252 | 28 | 0.035053 | 0.035053 | 0.037831 | 0.777778 | 0.777778 | 0.579365 | 0.014887 | 13543.634421 | 0.198413 |

## By architecture

| Architecture | Scope | Rows | Questions | Ref. recall | Recall@K | MRR | Cit. precision | Cit. coverage | Abs. accuracy | Unsupp. claim rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_hybrid_verified | applicable_retrieval | 72 | 72 | 0.729167 | 0.708333 | 0.491928 | 1.0 | 1.0 | 0.944444 | 0.130003 |
| adaptive_hybrid_verified | quality_flagged | 28 | 28 | 0.053571 | 0.053571 | 0.0625 | 1.0 | 1.0 | 0.857143 | 0.061357 |
| full_adaptive_verified | applicable_retrieval | 72 | 72 | 0.743056 | 0.708333 | 0.443317 | 1.0 | 1.0 | 0.916667 | 0.15516 |
| full_adaptive_verified | quality_flagged | 28 | 28 | 0.053571 | 0.053571 | 0.0625 | 1.0 | 1.0 | 0.857143 | 0.072625 |
| hybrid_no_verify | applicable_retrieval | 72 | 72 | 0.729167 | 0.729167 | 0.62814 | 1.0 | 1.0 | 1.0 | 0.0 |
| hybrid_no_verify | quality_flagged | 28 | 28 | 0.053571 | 0.053571 | 0.056546 | 1.0 | 1.0 | 0.5 | 0.0 |
| hybrid_rag | applicable_retrieval | 72 | 72 | 0.729167 | 0.729167 | 0.62814 | 1.0 | 1.0 | 1.0 | 0.0 |
| hybrid_rag | quality_flagged | 28 | 28 | 0.053571 | 0.053571 | 0.056546 | 1.0 | 1.0 | 0.5 | 0.0 |
| lexical_only | applicable_retrieval | 72 | 72 | 0.511574 | 0.511574 | 0.265211 | 1.0 | 1.0 | 1.0 | 0.0 |
| lexical_only | quality_flagged | 28 | 28 | 0.041668 | 0.041668 | 0.013096 | 1.0 | 1.0 | 0.5 | 0.0 |
| llm_only | applicable_retrieval | 144 | 72 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| llm_only | quality_flagged | 56 | 28 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.5 | 0.0 |
| semantic_only | applicable_retrieval | 72 | 72 | 0.467592 | 0.467592 | 0.225233 | 1.0 | 1.0 | 1.0 | 0.0 |
| semantic_only | quality_flagged | 28 | 28 | 0.029761 | 0.029761 | 0.044643 | 1.0 | 1.0 | 0.5 | 0.0 |
| semantic_rag | applicable_retrieval | 72 | 72 | 0.467592 | 0.467592 | 0.225233 | 1.0 | 1.0 | 1.0 | 0.0 |
| semantic_rag | quality_flagged | 28 | 28 | 0.029761 | 0.029761 | 0.044643 | 1.0 | 1.0 | 0.5 | 0.0 |

## Category lists

### ambiguous (4)
- `am-001`
- `am-003`
- `am-005`
- `am-007`

### applicable_retrieval (72)
- `cu-001`
- `cu-002`
- `cu-003`
- `cu-004`
- `cu-005`
- `cu-006`
- `cu-007`
- `cu-008`
- `cu-009`
- `cu-010`
- `cu-011`
- `cu-012`
- `cu-013`
- `cu-014`
- `cu-015`
- `cu-016`
- `cu-017`
- `cu-018`
- `cu-019`
- `cu-020`
- `cu-021`
- `cu-022`
- `cu-023`
- `cu-024`
- `cu-cf-001`
- `cu-cf-002`
- `cu-cf-005`
- `cu-cf-006`
- `cu-cf-007`
- `da-001`
- `da-002`
- `da-003`
- `da-004`
- `da-005`
- `da-006`
- `da-007`
- `da-008`
- `da-009`
- `da-010`
- `da-011`
- `da-012`
- `da-013`
- `da-014`
- `da-015`
- `da-016`
- `da-cf-002`
- `da-cf-003`
- `da-cf-004`
- `db-001`
- `db-002`
- `db-003`
- `db-004`
- `db-005`
- `db-006`
- `db-007`
- `db-008`
- `db-009`
- `mf-001`
- `mf-002`
- `mf-003`
- `mf-004`
- `mf-005`
- `mf-006`
- `mf-007`
- `mf-008`
- `mf-009`
- `mf-010`
- `mf-011`
- `mf-012`
- `mf-013`
- `mf-014`
- `mf-cf-002`

### concise_expected_answer (50)
- `am-004`
- `am-006`
- `am-008`
- `cu-002`
- `cu-004`
- `cu-005`
- `cu-006`
- `cu-007`
- `cu-009`
- `cu-012`
- `cu-013`
- `cu-014`
- `cu-017`
- `cu-020`
- `cu-021`
- `cu-022`
- `cu-023`
- `cu-024`
- `cu-cf-004`
- `cu-cf-006`
- `da-001`
- `da-002`
- `da-004`
- `da-006`
- `da-008`
- `da-009`
- `da-012`
- `da-013`
- `da-015`
- `da-016`
- `da-cf-002`
- `da-cf-004`
- `db-001`
- `db-002`
- `db-004`
- `db-005`
- `db-008`
- `nx-001`
- `nx-003`
- `nx-004`
- `nx-005`
- `nx-006`
- `nx-007`
- `nx-008`
- `nx-009`
- `nx-010`
- `nx-cf-001`
- `nx-cf-002`
- `nx-cf-003`
- `nx-cf-004`

### empty_reference_files (22)
- `am-001`
- `am-002`
- `am-003`
- `am-004`
- `am-005`
- `am-006`
- `am-007`
- `am-008`
- `nx-001`
- `nx-002`
- `nx-003`
- `nx-004`
- `nx-005`
- `nx-006`
- `nx-007`
- `nx-008`
- `nx-009`
- `nx-010`
- `nx-cf-001`
- `nx-cf-002`
- `nx-cf-003`
- `nx-cf-004`

### incomplete_ground_truth (14)
- `am-001`
- `am-002`
- `am-003`
- `am-004`
- `am-005`
- `am-006`
- `am-007`
- `am-008`
- `cu-cf-003`
- `cu-cf-004`
- `da-cf-001`
- `mf-cf-001`
- `mf-cf-003`
- `mf-cf-004`

### missing_pinned_files (6)
- `cu-cf-003`
- `cu-cf-004`
- `da-cf-001`
- `mf-cf-001`
- `mf-cf-003`
- `mf-cf-004`

### nonexistent_symbol (14)
- `nx-001`
- `nx-002`
- `nx-003`
- `nx-004`
- `nx-005`
- `nx-006`
- `nx-007`
- `nx-008`
- `nx-009`
- `nx-010`
- `nx-cf-001`
- `nx-cf-002`
- `nx-cf-003`
- `nx-cf-004`

## Missing pinned file references

| Question | Repo | Missing paths |
|---|---|---|
| `cu-cf-003` | codeforge_ai | app/services/claim_verification.py |
| `cu-cf-004` | codeforge_ai | app/services/graph_service.py |
| `da-cf-001` | codeforge_ai | app/services/claim_verification.py |
| `mf-cf-001` | codeforge_ai | app/services/claim_verification.py |
| `mf-cf-003` | codeforge_ai | frontend/src/views/RepositoryGraphView.tsx |
| `mf-cf-004` | codeforge_ai | frontend/src/views/RepositoryGraphView.tsx, app/services/claim_verification.py |

## Interpretation and limitations

- The 14 nonexistent-symbol questions have explicit absence ground truth and expected abstention; they are not incomplete answers.
- The 14 incomplete-ground-truth questions are the 8 non-abstention empty-reference open/misleading questions plus 6 questions whose referenced paths are absent from the pinned 132-file codeforge_ai index.
- Concise expected answers (<120 chars) are not automatically incomplete; they are listed for review.
- Retrieval metrics for flagged questions include expected abstentions/no-reference/missing-file cases and are not comparable to applicable retrieval without this separation.
- Missing pinned files may exist in the working tree/newer commits, but they are outside the frozen index; historical Phase 6.2 rows are preserved and not treated as applicable retrieval.
- No dataset, split, frozen index, or Phase 6.2 result was modified.
