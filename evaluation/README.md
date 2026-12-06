# Local retrieval and performance evaluation

`run_retrieval.py` measures the real configured retrieval path for one local repository and a caller-supplied expected file path. It reports retrieval mode, elapsed wall time, recalled expected paths, and reciprocal rank. It calls the configured embedding service when available and uses SQLite vectors if Qdrant is offline.

Example from the repository root:

```powershell
.\.venv\Scripts\python.exe .\evaluation\run_retrieval.py `
  --repository-id <local-repository-id> `
  --query "validate_repository_url" `
  --expected-path app/services/repository_service.py
```

The local repository ID, branch snapshot, and index must already exist. Re-importing/refreshing, model selection, warm/cold state, and Qdrant availability can change results. Expected paths are manual labels, not ground truth from an external benchmark.

## Recorded local smoke measurements

These are individual measurements from the development machine, not averages or performance guarantees:

| Operation | Configuration/input | Observed result |
| --- | --- | --- |
| Hybrid retrieval | `validate_repository_url`, top 8, expected `app/services/repository_service.py` | hybrid; 13,724.175 ms; recall@8 1.0; reciprocal rank 0.5 |
| RAG response in browser | question about `validate_repository_url`; Ollama-backed | retrieval 5,036.9 ms; generation 4,455.3 ms; 4,203 context characters |
| Embedding index | one 5-line synthetic Python chunk; `nomic-embed-text` | 1 real 768-dimensional chunk in 3,503.809 ms |
| Workflow draft in browser | test draft for `validate_repository_url`; `qwen2.5-coder:7b` | retrieval 2,129.1 ms; generation 10,349.6 ms; 2,115 context characters |
| GPU memory snapshot | after local chat and embedding requests | 4,632 MiB / 6,144 MiB reported used by `nvidia-smi`; Ollama reported Qwen 5.2 GB (18% CPU / 82% GPU, context 4,096) and Nomic 336 MB resident |

Retrieval numbers varied substantially between requests; the first measured search was slower than a later browser RAG request. These are endpoint wall times, not isolated model throughput. GPU memory is a machine snapshot and may include other processes. No full-corpus benchmark, concurrent load test, or quality comparison has been run.

## Reproduce provider and asset measurements

- Query live provider availability in **Settings** or `GET /providers/status`.
- `POST /repositories/{id}/embeddings/index` returns embedding duration and dimensions. For a meaningful indexing measurement, use a fresh isolated fixture or a repository with new chunks; an already-indexed repository will mostly report skipped work.
- RAG responses include `retrieval_ms`, `generation_ms`, and `context_chars`.
- Build the frontend with `Set-Location frontend; npm run build`; Vite prints raw and gzip asset sizes. The last verified build is recorded in `docs/PROJECT_PROGRESS.md`.

Qdrant was not running for these measurements. All successful vector retrieval used SQLite storage; this does not verify Qdrant insertion or search.
