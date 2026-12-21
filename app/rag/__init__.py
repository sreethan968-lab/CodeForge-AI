"""Retrieval, hybrid/adaptive RAG, claim verification, and abstention.

Implemented:
- BM25-style lexical retrieval and provider-generated embedding retrieval.
- Hybrid fusion, revision filtering, symbol-targeted retrieval, and bounded
  adaptive retries in `app/agents/rag_graph.py`.
- Deterministic claim extraction/verification and citation validation in
  `app/services/claim_verification.py` and `citation_validation.py`.
- Evidence-based abstention and quality assessment.

Provider-dependent:
- Chat synthesis requires a configured and available LLM. `/rag/query` accepts
  an explicit provider; when omitted, the default provider is used.
- Embedding retrieval requires an indexed embedding provider (local Ollama or
  an explicitly authorized OpenAI-compatible endpoint).

Disabled by default:
- Cloud LLM/OpenAI usage. The default `LLM_PROVIDER` is `none`; OpenAI is
  disabled unless explicitly enabled with a key/model.
- Remote embeddings when `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true`.

Experimental / mock-tested:
- The adaptive graph is exercised with mocked retrieval/LLM/verification in
  unit tests; live Ollama/OpenAI behavior is integration/evaluation evidence.
- Agent workflow drafts are review-only and are not execution workflows.

Unimplemented:
- No sandbox, code execution, patch application, or autonomous tool use.
- No general LLM hallucination scorer; verification is claim-level and
  behavior-only claims remain insufficient by design.
"""
