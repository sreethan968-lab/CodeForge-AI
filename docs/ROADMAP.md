# Roadmap

## Day 1 — foundation (this repository state)

- FastAPI service with `GET /` and `GET /health`
- Python virtual environment and pinned direct dependencies
- React + TypeScript dashboard
- Development proxy and restricted CORS
- Backend endpoint tests and a frontend production build
- Documentation for local Windows startup

## Later — not started

1. Repository import that records a path or URL and does not execute repository code.
2. Tree-sitter parsing and a code index.
3. Qdrant retrieval and a PostgreSQL metadata store.
4. LangGraph workflows for debugging, refactoring, and test generation.
5. LLM API integration with keys supplied only through the environment.
6. Human approval before any patch is written or any command is run.
7. Docker sandbox for command execution. Docker is unavailable in the current environment and is not required for Day 1.
8. Evaluation harness in `evaluation/` with recorded inputs, outputs, and scores.

Each item needs its own design review before implementation. Do not treat this list as installed capability.
