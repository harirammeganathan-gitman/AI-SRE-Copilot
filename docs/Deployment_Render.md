# Render Deployment Guide

This guide prepares AI SRE Copilot for a Render deployment. It does not deploy
or provision services. Review the selected plans and external dependencies
before syncing the Blueprint; the plans in `render.yaml` are paid plans.

## Architecture

The Blueprint defines:

- `ai-sre-copilot-api`: FastAPI web service.
- `ai-sre-copilot-ui`: Streamlit web service.
- `ai-sre-copilot-db`: Render PostgreSQL, restricted to internal connections.

The Blueprint runs in `AI_SRE_DEPLOYMENT_MODE=demo`. It does not require
ChromaDB or Ollama: database-backed incident management, corpus management,
review, GitHub import, and evaluation features remain enabled, while log
indexing, RAG search, and RCA investigation are disabled. The UI displays a
demo-mode banner and hides actions that require those AI services.
Both web services are pinned to the `main` branch and configured to deploy on
every commit to that branch.

The services are configured for Singapore. Change all three `region` values
together if a different region is preferred.

## Provision PostgreSQL

1. Review the database plan, region, database name, and user in `render.yaml`.
2. The Blueprint creates PostgreSQL 16 and disables external database access;
   the API connects using Render's internal connection string.
3. Keep the database and app services in the same region.
4. The migration runner creates a `schema_migrations` ledger and applies each
   numbered SQL file once, in order.

The runner is intended for a fresh database. If adopting a database whose
migrations were previously applied manually, do not run it until the existing
schema has been verified and its migration ledger has been appropriately
baselined.

## Configure environment variables

`render.yaml` sets non-secret API/UI settings and obtains `AI_SRE_DATABASE_URL`
from Render Postgres. During initial Blueprint setup, configure:

- `AI_SRE_GITHUB_WEBHOOK_SECRET` and `AI_SRE_GITHUB_TOKEN` only if enabling
  GitHub webhook verification and remote log retrieval.

The Streamlit API URL is set to the API's default Render hostname. Update
`AI_SRE_API_BASE_URL` if the API service name or domain changes. Update
`AI_SRE_ALLOWED_HOSTS` if you add an API custom domain.

See [.env.render.example](../.env.render.example) for the complete variable
inventory, including optional GitHub settings. Do not commit credentials.
Configure secrets in Render's environment settings only. Automatic
investigation remains disabled by default.

## Deploy the backend

The API uses `pip install .` and starts Uvicorn bound to `0.0.0.0:$PORT` with
reload disabled and one worker. Its paid Render pre-deploy command runs:

```shell
python scripts/run_migrations.py
```

The migration command must succeed before the new API instance starts. It
requires `AI_SRE_DATABASE_URL`, supplied by the Blueprint. You can also run it
manually from the repository root when that variable is available.

The Render health check uses `/health/live`, which verifies that the process is
responding and reports its deployment mode. In demo mode `/health/ready` checks
PostgreSQL only; it returns 503 when the database is unavailable. In full mode,
readiness also requires ChromaDB and Ollama. Neither mode verifies that all
database migrations are present, so migration success must be checked
separately.

## Deploy the frontend

The Streamlit service binds to `0.0.0.0:$PORT`, runs headlessly, and uses
`AI_SRE_API_BASE_URL` to reach the API. Its Render health check uses
`/_stcore/health`.

## Verify before accepting traffic

1. Confirm the Blueprint's service plans and region before creating resources.
2. Confirm database migrations 001–010 are logged in `schema_migrations`.
3. Request `GET /health/live`; expect HTTP 200.
4. Request `GET /health/ready`; expect HTTP 200 with PostgreSQL healthy and
   `deployment_mode` set to `demo`.
5. Open the Streamlit service and verify it can reach the API.
6. Smoke-test incident creation, corpus management, and GitHub failure import.

## Full deployment

To enable log indexing, RAG, and RCA investigation, set
`AI_SRE_DEPLOYMENT_MODE=full` on both web services and configure
`AI_SRE_CHROMA_URL` and `AI_SRE_OLLAMA_BASE_URL` on the API. Both endpoints
must be reachable from the API service over HTTPS or Render's private network.
ChromaDB must retain its index across deploys; Ollama must retain its model
files and have sufficient memory for the selected models. The Blueprint does
not provision either service. Verify `/health/ready` reports PostgreSQL,
ChromaDB, Ollama embeddings, and Ollama chat as healthy before using
investigation features.

## Remaining production considerations

- The API does not currently have general authentication. Do not expose
  sensitive incident/review operations publicly until access controls are
  added or an appropriate access layer is configured.
- In demo mode, RCA review and evaluation pages are available but may be empty
  on a fresh database until reports and review records are imported or created
  in a full-mode environment.
- Full mode depends on separately operated ChromaDB and Ollama services.
- The API health check is liveness-only. Monitor `/health/ready` separately.
- The Blueprint's paid plans incur charges after services are created.
