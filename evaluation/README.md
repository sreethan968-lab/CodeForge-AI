# Phase 6 — Academic research evaluation (local, Ollama)

Reproducible local evaluation of four RAG/LLM architectures on 100 grounded
repository questions, using real inference from the installed local Ollama
model (`qwen2.5-coder:7b`) and embeddings (`nomic-embed-text`). No paid API
calls, no mocked answers as evidence of accuracy.

## Components

- `dataset.py` — 100 questions across code understanding, dependency analysis,
  debugging, multi-file reasoning, ambiguous, misleading, and nonexistent
  targets, with reference files/lines, evidence, and abstain expectations.
  Snapshots are pinned by commit; see `METRICS.md` for formulas and limits.
- `benchmark.py` — runs the four architectures (A llm_only, B semantic_rag,
  C hybrid_rag, D adaptive_hybrid_verified) per question, scores per-row
  (abstention, recall@K, MRR, citation precision/reference recall,
  unsupported-claim rate, latency, retries, tokens where reported), and
  appends incrementally to `results/benchmark.jsonl` (+ `.csv`). Resumable:
  re-running skips completed (question, architecture) pairs.
- `ablations.py` — isolates components via variants: `llm_only` (baseline),
  `semantic_only`, `lexical_only`, `hybrid_no_verify`, and
  `full_adaptive_verified` (D). Writes `results/ablations.jsonl` (+ `.csv`).
- `hallucination_eval.py` — evaluates the deterministic claim verifier against
  20 manually labelled claims (supported/contradicted/insufficient_evidence),
  producing a confusion matrix and per-class P/R/F1 in
  `results/hallucination_verifier.json` + `confusion_matrix.json`.
- `analyze.py` — aggregates metrics, writes `summary_metrics.*`,
  `ablation_metrics.*`, `failures.{json,md}`, `confusion_matrix.json`, and
  self-contained SVG/HTML charts in `../charts/`.

## Running

From the repository root (with the repo imported/indexed and Ollama running):

```powershell
# 10-question pilot across all four architectures (fastapi)
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'.'); from evaluation.benchmark import run_benchmark; from evaluation.dataset import REPOSITORIES; print(run_benchmark(REPOSITORIES['fastapi']['id'], ['llm_only','semantic_rag','hybrid_rag','adaptive_hybrid_verified'], limit=10))"

# Full 100-question benchmark (resumable)
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'.'); from evaluation.benchmark import run_benchmark; from evaluation.dataset import REPOSITORIES; print(run_benchmark(REPOSITORIES['fastapi']['id'], ['llm_only','semantic_rag','hybrid_rag','adaptive_hybrid_verified']))"

# Ablations (resumable)
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'.'); from evaluation.ablations import run_ablations; from evaluation.dataset import REPOSITORIES; print(run_ablations(REPOSITORIES['fastapi']['id']))"

# Claim-verification hallucination evaluation
.\.venv\Scripts\python.exe evaluation\hallucination_eval.py

# Aggregate metrics + charts + failure cases
.\.venv\Scripts\python.exe evaluation\analyze.py
```

## Indexing the evaluation repository

`fastapi` must be imported and indexed (symbols, search documents, embeddings)
so retrieval works:

```powershell
.\.venv\Scripts\python.exe scripts\index_eval_repo.py e3cb8f5e78934ac38940244bf0d4020f
```

Embedding indexing is incremental and batched (`MAX_EMBEDDING_CHUNKS_PER_REQUEST`);
run the embed loop until it reports no more chunks. Semantic retrieval works
with however many chunks are present.

## Results and limitations

- Results are real local inference; rows with provider/infrastructure errors
  are recorded with `error` set and are not treated as successful answers.
- The Ollama client in this environment returns zero token usage, so token
  consumption is not measurable here; latency and context_chars are measured.
- fastapi embeddings may be partial during a run (semantic retrieval reflects
  coverage at run time).
- Substantive answer correctness is not auto-graded; the harness records
  objective signals and answer text for separate manual/LLM-judge grading.
- Single 7B model on one GPU; results are a reproducible local comparison,
  not a statistically powered ranking. See `METRICS.md` for full formulas,
  denominators, and limitations.
