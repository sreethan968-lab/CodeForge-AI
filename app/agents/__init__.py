"""Agent orchestration for review-only RAG and repository workflow drafts.

Implemented:
- LangGraph adaptive RAG in `app/agents/rag_graph.py` with retrieval,
  synthesis, deterministic claim verification, bounded refinement, and
  abstention.
- LangGraph review-only debug/refactor/test drafts in
  `app/agents/workflow_graph.py`, plus deterministic plans in
  `app/services/workflow_service.py`.
- Persistent workflow approval states in `app/services/workflow_storage.py`;
  approval changes audit state only.

Provider-dependent:
- Drafts/answers require a configured and available LLM. Explicit RAG provider
  selection is validated against that provider; no fallback to another provider.

Disabled by default:
- Cloud/OpenAI model use; local Ollama is the verified default runtime when
  explicitly configured.

Experimental:
- Model-backed drafts are proposals only. The reviewed unit tests cover
  evidence expansion, approval persistence, and review-only/no-LLM behavior;
  positive LLM draft synthesis is integration/manual evidence rather than a
  dedicated unit test.

Unimplemented:
- Autonomous tool use, code execution, sandboxing, patch application, test
  execution, background agents, and multi-agent orchestration.
"""
