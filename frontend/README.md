# CODEFORGE AI frontend

React + TypeScript dashboard for the local CODEFORGE AI backend.

From this directory:

```powershell
npm ci
npm run dev
```

The app is served at `http://127.0.0.1:5173` and proxies `/api` to FastAPI on port 8000. Start the backend using the instructions in the repository root [README](../README.md).

`npm run build` type-checks the app and creates the production build in `dist/`. Repository import, persistent file indexing, and the read-only Code Explorer are connected to the backend. The assistant, analysis, test-running, and activity views are placeholders.
