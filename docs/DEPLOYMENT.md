# Render deployment

The checked-in [render.yaml](../render.yaml) defines two Render services:

- `codeforge-ai-demo`: free React static site, served from the Render CDN.
- `codeforge-ai-api`: Python FastAPI service with an attached persistent disk for SQLite and imported bare repositories.

The static site calls the API at `/api/...` through the public API origin configured as the non-secret build-time `VITE_API_BASE_URL`. Production API middleware removes that prefix. No model credentials or API token are compiled into the frontend.

This is a single-owner portfolio deployment, not a multi-user product. The browser asks for the backend token in Settings, sends it once to the API, and receives a 12-hour `HttpOnly`, `Secure`, `SameSite=None` cookie. API responses require that cookie or a valid bearer token. CORS and unsafe cookie requests are restricted to the configured static-site origin. Do not share the token publicly.

## Exact setup

1. Review the local changes and checkpoint commit. Push the chosen branch to the GitHub repository yourself; this project task does not push or deploy.
2. In Render, choose **New → Blueprint**, connect `sreethan968-lab/CodeForge-AI`, and select the branch containing `render.yaml`.
3. Review the Blueprint before applying it. The API service uses the paid `1c-2g` plan and a 10 GB persistent disk. Applying it can create billable resources; do not confirm unless you approve the current price shown by Render.
4. Apply the Blueprint. Render generates `CODEFORGE_API_TOKEN` as a secret. Do not copy it into source, a Vite variable, an issue, or a public portfolio page.
5. Confirm the service URLs. The Blueprint expects:
   - Frontend: `https://codeforge-ai-demo.onrender.com`
   - API: `https://codeforge-ai-api.onrender.com`

   If Render assigns different hostnames (for example, because a name is unavailable), update **all three** values in the Render Dashboard and redeploy:
   - API `TRUSTED_HOSTS`: the API hostname only, without scheme or path.
   - API `CORS_ORIGINS`: the exact frontend origin, with `https://`.
   - Static-site `VITE_API_BASE_URL`: the API base URL, with `https://` and no trailing slash.

   These settings intentionally do not use wildcard origins or hosts.
6. Wait for the API health check to pass and the static-site deploy to finish. Open the frontend URL, open **Settings**, enter the service owner's `CODEFORGE_API_TOKEN`, and choose **Create secure session**. The Settings request must succeed before repository data is available. The issued cookie expires after 12 hours; authenticate again when needed.
7. Verify access boundaries:
   - `GET https://<api-host>/health` returns `{"status":"ok"}` without authentication.
   - `GET https://<api-host>/repositories` returns `401` without a session.
   - The same request succeeds after the Settings login.
   - An unapproved browser origin cannot read API responses or use the session for state-changing requests.
8. Configure hosted AI only if you separately approve a provider and its charges. Add provider variables and keys in the API service's Render **Environment** page only. Choose an OpenAI-compatible provider, its HTTPS base URL and model, and a separate embedding provider/model if desired. Keep `LLM_PROVIDER=none` and `EMBEDDING_PROVIDER=none` otherwise. Do not add credentials to `VITE_*` variables.
9. Keep an eye on **Logs**, **Metrics**, disk usage, and monthly usage. Test a restart/redeploy only after confirming the disk is mounted at `/var/data`; the database and bare clones both live beneath that path.

No deploy was performed or verified as part of this change. A successful local test/build is not evidence that the hosted services are live.

## Persistence, sizing, and free-tier limits

The API uses `CODEFORGE_DATA_DIR=/var/data`; `workspace/codeforge.db` becomes `/var/data/codeforge.db`, and repository clones are stored under `/var/data/repositories`. Both depend on the Blueprint's attached 10 GB disk. Render documents that free web services have ephemeral filesystems, cannot attach persistent disks, may spin down after 15 minutes without traffic, and can lose local files on restarts or spin-down. A free backend is therefore unsuitable for retaining imported repositories and SQLite data. The static frontend can remain free; the API disk-backed service cannot.

The disk is accessible to one service instance, so this configuration stays at one API instance and does not provide high availability. Snapshot availability is not a tested application backup/restore plan. Export important data separately before relying on it.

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

Prices change; check Render's live [pricing](https://render.com/pricing) before applying the Blueprint. At the pricing page checked on 2026-12-06, the API's `1c-2g` compute plan was listed at **$25/month** and persistent SSD storage at **$0.25/GB/month**. The configured 10 GB disk adds about **$2.50/month**, for an indicative base of **$27.50/month**, before bandwidth/build overages, taxes, or any pricing changes. The static site has no compute charge, but shared bandwidth and build-pipeline usage limits apply.

Hosted AI is a separate vendor bill. Chat models charge by input and output tokens; embedding models charge by input tokens. As one currently listed example, OpenAI's standard `gpt-4o-mini` rates are $0.15 per million input tokens and $0.60 per million output tokens; other models/providers differ, and rates can change. See the vendor's current [API pricing](https://developers.openai.com/api/docs/pricing). A request-count limit is not a spend cap. Set a provider budget/usage alert before entering an API key. No paid provider, key, or external AI operation has been configured by this change.

## Deliberate exclusions

- Docker execution/sandboxing and automatic code/test execution stay disabled.
- Local Docker Compose remains optional; the Render Blueprint uses native Python and a static site.
- Qdrant remains optional and is not included in the Render services. SQLite vector fallback and lexical search remain available.
- The generated global token is owner access to every repository. User accounts, role-based access, per-repository ACLs, token rotation UI, and public anonymous access are not implemented. Do not publish the token or treat this as a secure multi-tenant deployment.
