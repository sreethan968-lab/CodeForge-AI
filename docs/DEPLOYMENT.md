# Render deployment

The checked-in [render.yaml](../render.yaml) defines two Render services:

- `codeforge-ai-demo`: free React static site, served from the Render CDN.
- `codeforge-ai-api`: free Python FastAPI web service.

The static site calls the API at `/api/...` through the public API origin configured as the non-secret build-time `VITE_API_BASE_URL`. Production API middleware removes that prefix. No model credentials or API token are compiled into the frontend. The Blueprint does not configure paid services, persistent disks, hosted AI providers, Docker, or Qdrant.

The **Public demo** view uses only synthetic files bundled into the frontend. It is read-only and makes no API calls. The rest of the application remains owner-authenticated: the browser asks for the backend token in Settings, sends it once to the API, and receives a 12-hour `HttpOnly`, `Secure`, `SameSite=None` cookie. Repository, search, workflow, and other data APIs require that cookie or a valid bearer token. The token is never shared with demo visitors. CORS and unsafe cookie requests are restricted to the configured static-site origin. Do not share the token publicly.

This is not a public repository browser or multi-user product. No imported repository, local workspace, or real user data is seeded into the public demo.

> **Free-tier data warning:** Render's free web service has an ephemeral filesystem and cannot attach a persistent disk. This Blueprint stores SQLite and imported repositories under `/tmp/codeforge-data`; they may disappear on restart, redeploy, or spin-down. The free service can also spin down after inactivity. This is a temporary demonstration configuration, not reliable persistent hosting.

## Exact setup

1. Ensure the branch you want to deploy contains `render.yaml` and is pushed to GitHub.
2. In Render, choose **New → Blueprint**, connect `sreethan968-lab/CodeForge-AI`, and select the branch containing `render.yaml`. Validate the Blueprint against the official schema `https://render.com/schema/render.yaml.json` (0 errors expected).
3. Review the Blueprint. Both services use Render's free tier; the API uses `PYTHON_VERSION=3.13.15` (no `pythonVersion` field), no persistent disk or paid provider is configured. Check Render's current limits before applying.
4. Apply the Blueprint. Render generates `CODEFORGE_API_TOKEN` as a secret. Do not copy it into source, a Vite variable, an issue, or a public portfolio page.
5. Confirm the service URLs. The Blueprint expects:
   - Frontend: `https://codeforge-ai-demo-jqs7.onrender.com`
   - API: `https://codeforge-ai-api-jqs7.onrender.com`

   If Render assigns different hostnames (for example, because a name is unavailable), update **all three** values in the Render Dashboard and redeploy:
   - API `TRUSTED_HOSTS`: the API hostname only, without scheme or path.
   - API `CORS_ORIGINS`: the exact frontend origin, with `https://`.
   - Static-site `VITE_API_BASE_URL`: the API base URL, with `https://` and no trailing slash.

   These settings intentionally do not use wildcard origins or hosts.
6. Wait for the API readiness check to pass and the static-site deploy to finish. The Blueprint uses `/ready` for Render health checks; `/health` remains a lightweight liveness endpoint. Open the frontend URL, open **Settings**, enter the service owner's `CODEFORGE_API_TOKEN`, and choose **Create secure session**. The Settings request must succeed before repository data is available. The issued cookie expires after 12 hours; authenticate again when needed.
7. Verify access boundaries:
   - `GET https://<api-host>/health` returns `{"status":"ok"}` without authentication (liveness).
   - `GET https://<api-host>/ready` returns `{"status":"ready","database":"ok"}` when the SQLite schema is available; it returns 503 if the database or schema is unavailable.
   - `GET https://<api-host>/repositories` returns `401` without a session.
   - The same request succeeds after the Settings login.
   - An unapproved browser origin cannot read API responses or use the session for state-changing requests.

   On the currently deployed `70431ef`, `/ready` returns 401 because the new public readiness route is not live. After deploying the final checkpoint, verify `/ready` returns 200; if it remains 401, do not treat the deployment as verified.
8. Open **Public demo** in the frontend. Confirm that the synthetic files can be browsed without logging in and that repository APIs remain unauthenticated only for health and session bootstrap—not for repository data.
9. Leave `LLM_PROVIDER=none`, `EMBEDDING_PROVIDER=none`, and `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true`. The demo explains that AI features are unavailable. Configure providers only if you separately approve their charges; credentials belong only in the API service's Render **Environment** page, never in `VITE_*` variables. The separate MCP server remains disabled by default and is not started by this Blueprint; no ChatGPT connector/tunnel configuration is applied here.
10. Keep an eye on **Logs**, **Metrics**, free-tier usage, and whether temporary repository data is still present. Do not rely on the service filesystem for backups.

No Render resources were activated, and no deployment was performed or verified as part of this change. A successful local test/build is not evidence that the hosted services are live.

## Optional GitHub metadata token

The repository import makes one GitHub REST API request to read public repository metadata before cloning so the configured size limit can be enforced. Without a token, GitHub allows 60 such requests per hour per source IP. Render shares outbound IP ranges across all services in a region, so unauthenticated requests can receive `403`/`429` rate-limit responses even when this app is barely used.

`GITHUB_TOKEN` is optional and backend-only. `render.yaml` declares it with `sync: false`, so its value is never stored in Git and must be set in the Render Dashboard. When present, it is sent only as an `Authorization: Bearer` header from the API service to `api.github.com`; it is never logged, returned to the browser, placed in a clone URL, or exposed through a `VITE_*` variable. Leaving it empty preserves the current unauthenticated behavior.

To create and configure it:

1. In GitHub, create a **fine-grained personal access token** with **Public Repositories (read-only)** repository access and **no additional repository permissions** (repository metadata is read-only by default). Alternatively, a classic token with **no scopes** works for public metadata only. Do not grant write, admin, or private-repository permissions.
2. In the Render Dashboard, open the **codeforge-ai-api** web service (not the static site) and go to **Environment**.
3. Add an environment variable named `GITHUB_TOKEN` with the token as its value, then save. Do not add it to `render.yaml`, `.env`, GitHub Actions, or any frontend/Vite variable.
4. Let Render redeploy the API service and confirm `/ready` still returns `200`.
5. Rotate the token periodically by regenerating it in GitHub and updating the Render environment variable. Never reuse `CODEFORGE_API_TOKEN` for this purpose.

If you later see `GitHub temporarily refused the repository size check` with a retry time, the token is missing, invalid, or exhausted; check the GitHub token and retry after the stated delay. The app does not retry GitHub requests automatically and never bypasses GitHub rate limits.

## Storage, sizing, and free-tier limits

The API uses `CODEFORGE_DATA_DIR=/tmp/codeforge-data`; SQLite and imported bare repositories are stored there on the service's ephemeral filesystem. Render documents that free web services cannot attach persistent disks, may spin down after 15 minutes without traffic, and can lose local files on restarts or spin-down. Re-import repositories and recreate indexes when data is lost. For persistent storage, a paid web-service plan with a persistent disk is required; that configuration is intentionally not included or activated here.

This configuration is for a temporary, single-instance demonstration and does not provide high availability or a tested application backup/restore plan. Export anything important separately; data stored on the free service may be removed without notice.

Configured resource guardrails are:

| Limit | Render value |
|---|---:|
| Request body | 64 KiB |
| Stored repositories | 5 |
| Repository Git size | 100 MiB |
| Tracked files per repository | 10,000 |
| New imports | 2 per hour |
| AI/embedding operations | 8 per minute |
| New embedding chunks indexed per request | 5 |
| General requests | 180 per minute |
| Login attempts | 10 per 15 minutes |
| Git import timeout | 120 seconds |
| LLM request timeout | 45 seconds |
| Embedding request timeout | 20 seconds |

These are per-instance in-memory throttles, not a distributed quota or DDoS control. Render's ingress protection and provider-side usage budgets remain important. Hosted model costs are not capped by this app.

## Cost notes

The configured static site and API use Render's free tier, subject to Render's current usage limits and policies. Check Render's live [pricing](https://render.com/pricing) before applying the Blueprint; free-tier availability and limits can change. A future persistent disk-backed API would require a paid plan and is not part of this configuration.

Hosted AI is a separate vendor bill and is disabled in this Blueprint. Chat models charge by input and output tokens; embedding models charge by input tokens. As one listed example checked on 2026-12-06, OpenAI's standard `gpt-4o-mini` rates are $0.15 per million input tokens and $0.60 per million output tokens; other models/providers differ, and rates can change. See the vendor's current [API pricing](https://developers.openai.com/api/docs/pricing). A request-count limit is not a spend cap. Set a provider budget/usage alert before separately configuring an API key. No paid provider, key, or external AI operation has been configured.

## Deliberate exclusions

- Docker execution/sandboxing and automatic code/test execution stay disabled.
- Local Docker Compose remains optional; the Render Blueprint uses native Python and a static site.
- Qdrant remains optional and is not included in the Render services. SQLite vector fallback and lexical search remain available.
- The generated global token is owner access to every repository. User accounts, role-based access, per-repository ACLs, token rotation UI, and public anonymous access are not implemented. Do not publish the token or treat this as a secure multi-tenant deployment.
