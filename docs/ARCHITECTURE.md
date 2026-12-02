# Architecture

Day 1 is a local two-process application. The browser talks only to the Vite development server. That server forwards `/api` to the FastAPI process and strips the prefix.

```text
Browser
  -> Vite (127.0.0.1:5173)
       /api/health -> FastAPI (127.0.0.1:8000/health)
       /api/       -> FastAPI (127.0.0.1:8000/)
```

CORS allows `http://localhost:5173` and `http://127.0.0.1:5173` for direct API calls during development. Credentials and non-GET methods are not enabled.

## Backend modules

| Module | Day 1 responsibility |
| --- | --- |
| `app/main.py` | Create the FastAPI app and attach CORS |
| `app/api` | HTTP routes |
| `app/core` | Settings loaded from the environment |
| `app/agents` | Reserved. No agent runtime |
| `app/services` | Reserved. No repository or editing services |
| `app/rag` | Reserved. No indexing or retrieval |

The frontend is a static React application. Disabled controls mark workflows that do not exist yet. The only live behavior is the backend connection status.

## Boundaries

- The API does not clone repositories and does not execute repository code.
- No model provider, database, or vector store is configured.
- Secrets are not stored in the repository. `.env.example` lists non-secret defaults.

## Planned components

These are targets for later phases. They are not dependencies and have no code paths in this foundation.

| Component | Intended role |
| --- | --- |
| LangGraph | Multi-step agent workflows |
| Tree-sitter | Structural parsing of repository source |
| Qdrant | Vector storage for retrieval |
| PostgreSQL | Durable application data |
| LLM APIs | Model calls behind an explicit service boundary |
| Docker sandbox | Isolated execution of generated or repository code |
| Human approval | Gate before applying edits or running commands |
| AI evaluation | Offline scoring of agent outputs, under `evaluation/` |
