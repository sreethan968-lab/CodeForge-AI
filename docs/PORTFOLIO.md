# Portfolio and demonstration notes

## Demonstration walkthrough

1. On the public Render site, open **Public demo** to browse the synthetic, read-only Task Board sample. It uses no backend API, imported repository, or real user data; hosted AI is unavailable in the free configuration.
2. For a local authenticated walkthrough, start Ollama with `qwen2.5-coder:7b` and `nomic-embed-text`, then start FastAPI and Vite using the commands in the [README](../README.md).
3. Open **Repositories**, import a public HTTPS GitHub repository, and open **Code Explorer**. Point out the indexed commit, read-only snapshot, language filters, and source preview.
4. Use **Check for updates** to show the remote/indexed revision comparison. If a newer revision exists, explain the confirmation step; do not refresh a repository during a demo unless the update is intended.
5. Open **Search**, try keyword mode, then select **Hybrid semantic** and search a behavior phrase. Show retrieval mode, file path, line range, and evidence snippet. The backend remains useful through SQLite fallback if Qdrant is offline.
6. Open **Assistant**, ask a narrow question about a symbol present in the selected snapshot, and inspect its returned source locations and measured retrieval/generation/context fields.
7. Open **Workflows**, select Debug, Refactor, or Test, and request a draft tied to a repository behavior. Emphasize that the draft is model output, requires inspection, and is not applied or run.
8. Optionally submit the draft for approval and open **Activity** to review its persisted text and decision state. Approval records are audit metadata only; they do not enable execution.
9. Open **Settings** to show live provider checks and context/output limits. Qdrant should be described as unavailable unless a live installation has been verified.

Use a small public repository with clear symbols for a reliable demo. The model may decline to answer when retrieved evidence is insufficient; that is preferable to inventing behavior.

## Resume-ready project description

**CODEFORGE AI — local repository intelligence workspace**
Built a read-only GitHub repository indexing platform with FastAPI, React/TypeScript, SQLite, Tree-sitter, Ollama embeddings and chat, hybrid lexical/vector retrieval, and LangGraph-based RAG/workflow drafts. Implemented explicit atomic-style snapshot refresh with revision-aware index invalidation, source-line citation validation, persistent human review records, and provider/context telemetry. Kept imported code and generated tests non-executable; added regression tests, CI, and reproducible retrieval smoke measurements.

Do not claim live Qdrant, sandboxed execution, patch application, or broad benchmark accuracy until those are independently demonstrated.

## Technical interview topics

- **Snapshot refresh:** compare remote refs to recorded commit; stage a new bare clone; calculate additions/changes/deletions by path and object ID; transactionally update SQLite; restore the previous bare clone if metadata commit fails; reindex changed paths only.
- **Index correctness:** key derived content to repository, path, Git object ID, provider/model, chunk range, and vector dimensions; filter retrieval to current revisions; delete stale Qdrant points when reachable; keep local SQLite fallback.
- **Grounding:** combine BM25-style lexical ranking and real cosine similarity; include source locations; validate model-emitted path/line references against retrieved evidence; treat citation presence as traceability, not proof of answer truth.
- **Resource limits:** local defaults target constrained hardware (4K context, 256 output tokens, bounded retrieved characters); report retrieval, generation, and context metrics and allow `.env` overrides.
- **Safety:** Git bare clones only, bounded previews, no checkout or host execution, review-only diff/test output, explicit approval state, HTTPS for remote providers, and loopback-only plaintext HTTP.
- **Tradeoffs and remaining work:** SQLite is simple and local but not multi-user; external Qdrant is unverified; model quality needs a curated larger benchmark; execution requires a separately reviewed sandbox and authorization design.

## Reproducible evidence

See [evaluation/README.md](../evaluation/README.md) for the local retrieval command, environment, measured smoke result, and evaluation limits.
