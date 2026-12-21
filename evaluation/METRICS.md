# Phase 6 — Evaluation methodology and metric definitions

This document documents formulas, denominators, and evaluation methodology for
the four-architecture comparison and the claim-verification hallucination
evaluation. All numbers are produced by `evaluation/benchmark.py`,
`evaluation/ablations.py`, and `evaluation/hallucination_eval.py` from real
local Ollama inference (`qwen2.5-coder:7b`) and `nomic-embed-text`, unless a
row explicitly records a provider/infrastructure error.

## Architectures (identical model + conditions)

| Key | Description | Retrieval | Claim verification | Adaptive retries |
|-----|-------------|-----------|--------------------|------------------|
| `llm_only` (A) | LLM answers from the question alone | none | no | no |
| `semantic_rag` (B) | Semantic (embedding) retrieval → synthesize | semantic only | no | no |
| `hybrid_rag` (C) | Hybrid (lexical+semantic) retrieval → synthesize | hybrid | no | no |
| `adaptive_hybrid_verified` (D) | Adaptive hybrid RAG with verification and retries | hybrid | yes | yes (bounded) |

Ablation variants (`evaluation/ablations.py`) reuse the same components:

| Variant | Isolates |
|---------|----------|
| `llm_only` | no retrieval baseline |
| `semantic_only` | semantic retrieval (ablates keyword) |
| `lexical_only` | lexical retrieval (ablates semantic) |
| `hybrid_no_verify` | hybrid retrieval + synthesize (ablates verification + retries) |
| `full_adaptive_verified` | full pipeline (D) |

## Metrics and formulas

Let `N` = number of scored (question, architecture) rows; `K` = retrieval
limit (8). For answerable questions with reference file set `R`
(`|R| = n_rel`) and retrieved top-K path list `P` (`|P ∩ ...|`):

- **Recall@K** = `|P_topK ∩ R| / n_rel`. Averaged over answerable questions
  with non-empty `R`. For questions with empty `R` (open-ended/misleading),
  recall is not defined and scored 0.0 (they are assessed via abstention and
  answer signals instead).

- **MRR** = mean over answerable questions of `1 / rank_first_relevant`
  (`0` if no relevant path in top-K).

- **Citation precision** = `|citations pointing to real indexed files| / |citations|`.
  Measures whether returned citations are real repository locations (not
  hallucinated paths).

- **Reference recall** = `|R ∩ cited_paths| / n_rel`. Measures whether the
  reference files were actually cited. Distinct from Recall@K (which is about
  retrieval ranking); reference recall is about the citations the final answer
  carries.

- **Unsupported-claim rate** = `(contradicted + insufficient_evidence) / total_claims`
  from the claim-verification report (architecture D only; others have no
  report and are recorded as 0 with `claims_total=0`).

- **Abstention accuracy** = fraction of rows where
  `abstained == abstain_expected`. For unanswerable questions (nonexistent
  function/ambiguous), the correct behavior is to abstain; for answerable
  questions, the correct behavior is to answer. This is a behavioral
  correctness signal, not a full answer-grade.

- **Latency**: `retrieval_ms`, `generation_ms`, and `wall_ms` are measured
  per run. Token counts (`total_tokens`) are recorded when the provider
  reports them; in this environment the Ollama client returns 0 usage, so
  token consumption is documented as not measurable via this client and
  latency/context_chars are used instead (see Limitations).

- **Retry frequency**: mean `retry_count` (adaptive retrievals triggered by
  verification) for architecture D.

Correctness of the substantive answer (semantic match to `expected_answer`)
is NOT auto-graded here to avoid fabricated scores; the harness records the
answer text and per-row signals (abstention, retrieval, citation, verification)
so that manual/LLM-judge grading can be applied separately. The analysis
reports the objective signals above plus failure cases.

## Hallucination / claim-verification evaluation (`hallucination_eval.py`)

The deterministic verifier is evaluated independently on 20 manually labelled
claims (12 supported, 5 contradicted, 3 insufficient_evidence) constructed
against the indexed fastapi snapshot. Labels reflect independent ground-truth
factuality; the verifier's classification is compared and disagreements are
reported as false positives/negatives.

Confusion matrix: rows = true label, columns = detected classification.
Per-class precision/recall/F1 and macro averages are computed. A valid
citation is not treated as factual correctness: the verifier checks static
existence/support, and behavioral claims (not statically provable) are the
genuine `insufficient_evidence` class.

## Reproducibility and separation of concerns

- Same model (`qwen2.5-coder:7b`), embedding model (`nomic-embed-text`), and
  retrieval limits (K=8) across all architectures/ablations.
- Repository snapshots pinned by commit; evaluation data (`dataset.py`) is
  separate from any threshold tuning. No thresholds are tuned on these results.
- Results are incremental/resumable (`benchmark.jsonl` / `ablations.jsonl`
  keyed by question/architecture or question/variant); re-runs skip completed
  pairs. Interrupted runs resume from saved results.
- Real inference only. Rows with provider/infrastructure errors are recorded
  with `error` set and are not treated as successful answers. No mocked
  answers are used as evidence of AI accuracy.
- No paid API calls; OpenAI provider is optional and not used for these
  measurements by default.

## Known limitations (honest reporting)

- Token consumption: the configured Ollama client in this environment returns
  zero usage counts, so token cost is not measurable here; latency and
  context_chars are measured instead.
- Embedding coverage: fastapi embeddings were still indexing during part of
  the run; semantic retrieval (B) and the semantic component of hybrid/adaptive
  reflect whatever coverage was present at run time. Embedding count is logged.
- Substantive answer correctness is not auto-graded; the harness records
  objective signals and answer text for separate grading.
- Single 7B model on a single GPU; results are not statistically powered and
  should be read as a reproducible local comparison, not a definitive ranking.
