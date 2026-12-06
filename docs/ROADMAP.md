# Roadmap and capability status

This roadmap distinguishes working local integrations from future or externally blocked capabilities. Test/build status and measured results are recorded in [PROJECT_PROGRESS.md](./PROJECT_PROGRESS.md).

## Implemented and locally verifiable

- **Repository ingestion:** public HTTPS GitHub bare clones, safe tracked-file metadata, persistent SQLite records, read-only source preview.
- **Refresh:** remote commit check, visible indexed commit, explicit user confirmation, staged snapshot replacement, transactional file/commit deltas, changed-file reindexing, delete/rename invalidation, rollback on metadata failure.
- **Structure:** Tree-sitter parsing and persistent symbols for Python, JavaScript, and TypeScript.
- **Search:** SQLite keyword search, real provider-generated embeddings, hybrid semantic/keyword retrieval, and local SQLite vector fallback.
- **AI:** configurable Ollama/OpenAI-compatible provider clients, LangGraph RAG, verifiable path/line citation filtering, and measured retrieval/generation/context metadata.
- **Draft workflows:** model-backed debugging, refactoring, and test-generation drafts with persistent review details and approval decisions. Generated content is never automatically applied or executed.
- **Release hygiene:** additive SQLite migrations, focused regression coverage, local CI workflows, `.env`/database/repository/model exclusions, and setup/architecture/portfolio documentation.

## External validation still required

### Deployment and authentication

The repository includes a Render Blueprint for a free native Python API and static React site. The API's SQLite and repository workspace use ephemeral storage on the free tier; do not rely on them surviving restarts or spin-down. Production bearer authentication fails closed, with HttpOnly cookie sessions, exact CORS/host allowlists, and request/resource limits. The public frontend demo is a separate synthetic, read-only sample and does not access API data. The Blueprint has not been applied or live-verified. The shared API token is owner-only and is not multi-user authorization. Persistent storage requires a separately approved paid plan; backup/restore operations, identity accounts, per-repository authorization, and deployment monitoring remain to be designed and verified.

### Qdrant

Integration code supports local Qdrant collection validation, 768-dimensional cosine vectors for the verified Nomic configuration, point insertion, filtered retrieval, stale path cleanup, and SQLite fallback. The host currently has no installed Docker Desktop and no live Qdrant. Do not describe Qdrant as operational until Docker is authorized/installed and live insertion plus repository-scoped retrieval pass.

Manual Windows steps are in the [README](../README.md#optional-qdrant-on-windows). Docker Desktop installation requires administrator approval; do not bypass elevation or Windows security controls.

### Model evaluation and performance

The local retrieval evaluator reports recall@k, reciprocal rank, and latency for expected file paths. It is a small reproducible smoke test, not a representative benchmark. Local Ollama live inference has been verified, but quality, concurrency, throughput across large repositories, and memory under sustained load are not comprehensively benchmarked. See [evaluation results](../evaluation/README.md).

### Sandbox and release deployment

No imported source, generated code, or tests execute on the host. A Docker execution sandbox is not implemented or verified. Multi-user isolation, PostgreSQL, hosted production verification, and remote-provider paid operations are not enabled.

## Next milestones

1. Install Docker Desktop only with explicit administrator approval; validate persistent Qdrant storage, collection dimensions, real point insertion, filtered search, and refresh cleanup.
2. Expand retrieval cases and record repeated cold/warm latency and memory measurements on a stated dataset and hardware configuration.
3. Design an isolated sandbox and a separate authorization model before adding any code/test execution or patch application.
4. Add identity accounts and multi-user persistence only if the product moves beyond a private single-owner demonstration.
