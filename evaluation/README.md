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
  self-contained SVG/HTML charts in `../charts/`. This is the full-suite
  aggregator; run it only after the full 100-question benchmark is complete,
  because its outputs are not labeled preliminary.
- `preliminary_selection.json` — the stratified 30-question subset (all
  categories, both repositories, 4 nonexistent abstention items, 2 ambiguous,
  2 misleading, 5 codeforge_ai).
- `preliminary.py` — runs only missing (question_id, configuration) pairs for
  the 30-question subset across all nine configurations. It reuses valid rows,
  retries errors/empty non-abstained answers, and writes
  `results/preliminary_run_status.json`.
- `analysis_preliminary.py` — generates preliminary-only metrics, CSVs, charts
  in `charts/preliminary/`, and reports in `reports/`, all explicitly labeled
  `PRELIMINARY (n=30)`. It uses canonical latest-valid rows and documents
  preserved raw rows/retries in `results/preliminary_provenance.json`.

Per-question routing is used for every experiment: each question is executed
against its own repository snapshot, so codeforge_ai questions are not answered
with fastapi files. Runs append to JSONL and retry error/empty rows on resume.

## Running

From the repository root (with the repo imported/indexed and Ollama running):

```powershell
# Preliminary 30-question x 9-config subset (reuses valid rows, runs missing only)
.\.venv\Scripts\python.exe evaluation\preliminary.py

# Generate preliminary-only metrics, charts, and reports (labeled n=30)
.\.venv\Scripts\python.exe evaluation\analysis_preliminary.py

# Full 100-question benchmark (resumable; both repositories, all configurations)
.\.venv\Scripts\python.exe evaluation\benchmark.py
.\.venv\Scripts\python.exe evaluation\ablations.py

# Run/resume an explicit subset (e.g., one question or specific IDs)
.\.venv\Scripts\python.exe evaluation\benchmark.py --question-ids cu-001,db-004
.\.venv\Scripts\python.exe evaluation\ablations.py --question-ids cu-001,db-004

# Claim-verification hallucination evaluation
.\.venv\Scripts\python.exe evaluation\hallucination_eval.py

# Full-suite aggregate + charts (only after the full 100-question run; outputs are not preliminary)
.\.venv\Scripts\python.exe evaluation\analyze.py
```

## Preliminary 30-question run

The current deliverable is a stratified 30-question subset (25 fastapi, 5
codeforge_ai; all 7 categories; 4 nonexistent abstention items; 2 ambiguous
and 2 misleading items). It is complete across all nine configurations:
120/120 benchmark rows and 150/150 ablation rows. One superseded empty-answer
`mf-002`/`llm_only` ablation row is retained in raw JSONL for audit; canonical
analysis uses the latest valid retry. See
`reports/PRELIMINARY_RESEARCH_REPORT.md`,
`reports/PRELIMINARY_FINDINGS_SUMMARY.md`, and
`results/preliminary_provenance.json`.

The full 100-question benchmark is paused at 30/100 questions and remains
resumable. No full-benchmark process was started or left running. Run
`benchmark.py`/`ablations.py` without filters to execute only the remaining
70 questions / 630 configurations.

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
- Full-suite derived files (`summary_metrics.*`, `analysis_summary.json`,
  `failures.*`) may be stale from earlier partial runs and are not used for
  the preliminary report. Preliminary JSON/CSV artifacts and the raw JSONL
  are authoritative for n=30; regenerate full aggregates only after the full
  100-question run.
