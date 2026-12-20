# Phase 6.3 Performance Investigation

- fastapi pinned revision 0f7b6fd38a70f53680cc4b78123873c41c6ae04a; files 3291; embedding rows 13891.

## Cold vs warm component latency

| Benchmark | Cold ms | Warm ms | Cold/warm |
|---|---:|---:|---:|
| score_embeddings | 4502.138 | 4516.036 | 0.9969 |
| bm25_index_search | 4656.519 | 569.372 | 8.1783 |
| hybrid_retrieval | 10998.302 | 5423.62 | 2.0279 |
| query_refine_targeted_retrieval | 3865.061 | 19.981 | 193.4368 |

- Embedding score cache engaged: False (NumPy available: False; cache entries after measurement: 0). The score_embeddings cold/warm values therefore use the pure-Python fallback when NumPy is unavailable.

## Mocked graph call counts

| Path | retrieve | synthesize | verify | refine | Wall ms (orchestration) |
|---|---:|---:|---:|---:|---:|
| initial sufficient | 1 | 1 | 1 | 0 | 4.295 |
| adaptive max retries (3 attempts, 2 refines) | 3 | 3 | 3 | 2 | 11.1 |

## Actual saved rows by architecture

| Architecture | Rows | Retry rows | Mean retries | Wall ms mean | Retrieval ms mean | Generation ms mean |
|---|---:|---:|---:|---:|---:|---:|
| adaptive_hybrid_verified | 100 | 21 | 0.39 | 26207.456 | 6362.547 | 12666.12 |
| full_adaptive_verified | 100 | 27 | 0.49 | 25616.183 | 6093.934 | 9303.431 |
| hybrid_no_verify | 100 | 0 | 0.0 | 17696.818 | 0.0 | 10922.314 |
| hybrid_rag | 100 | 0 | 0.0 | 23080.896 | 6528.504 | 16287.092 |
| lexical_only | 100 | 0 | 0.0 | 7777.57 | 0.0 | 6688.774 |
| llm_only | 200 | 0 | 0.0 | 9425.952 | 0.0 | 9091.074 |
| semantic_only | 100 | 0 | 0.0 | 15988.855 | 0.0 | 10085.818 |
| semantic_rag | 100 | 0 | 0.0 | 21883.095 | 5549.642 | 16067.009 |

## Interpretation

- BM25 and hybrid/refine caches show cold-to-warm reductions; the embedding matrix score cache did not engage because NumPy is unavailable, so score_embeddings used the pure-Python fallback.
- The adaptive max-retry mocked path adds a second/third retrieve/synthesize/verify and two refines; the saved rows show 21/27 retry rows for adaptive/full_adaptive.
- Saved adaptive/full_adaptive wall/retrieval/generation means are actual inference measurements; verification latency is not stored in the Phase 6.2 JSONL.
- Cold/warm here is in-process cache warming, not full process/model/OS cold start. Token/cost metrics remain unavailable.
