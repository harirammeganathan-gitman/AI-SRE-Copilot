# AI SRE Copilot v2.0.0 — GitHub Actions Incident Integration

**Release type:** Portfolio release candidate  
**Status:** Implemented; not production-certified

## Summary

v2.0.0 adds GitHub Actions as an external source of incident signals. Failed
workflow runs and jobs can be imported, persisted, indexed as incident
evidence, investigated through the existing RCA workflow, reviewed, and
included in evaluation metrics.

This release does not replace or modify the authoritative RCA generation or
validation path. GitHub integration is manual-investigation by default.

## Highlights

### Workflow event ingestion

- Accepts native `workflow_run` and `workflow_job` webhook events.
- Verifies `X-Hub-Signature-256` with the configured HMAC-SHA256 secret.
- Acknowledges successful and unsupported events without creating incidents.
- Provides a normalized manual import endpoint.
- Uses repository and run identity for idempotent import behavior.

### Incident evidence

- Creates or reuses a deterministic P3 incident for an imported run.
- Stores repository, workflow, branch, commit SHA, run ID, status, conclusion,
  and trigger time.
- Captures job name, failed step, failure message, and relevant log excerpt
  where available.
- Uses existing document ingestion so evidence participates in the existing
  retrieval workflow.

### Optional log capture

- Uses the GitHub Actions API only when `AI_SRE_GITHUB_TOKEN` is configured.
- Restricts redirected downloads to expected HTTPS hosts.
- Applies bounded sizes and redacts common token/credential patterns before
  persistence.
- Manual import can provide a log excerpt directly.

### Investigation and evaluation

- Adds a CI/CD specialist for test, build, Docker build, and deployment
  patterns.
- Keeps the existing LangGraph and RCA/validator workflows as the source of
  investigation behavior.
- Auto-investigation defaults to disabled and can be manually triggered.
- Adds run/incident history and integration metrics for investigation success
  and linked human-review outcomes.

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/integrations/github/webhook` | Receive signed GitHub workflow events. |
| `POST` | `/api/v1/integrations/github/import` | Manually import a normalized failed run. |
| `GET` | `/api/v1/integrations/github/runs` | List persisted run history. |
| `GET` | `/api/v1/integrations/github/incidents` | List imported incident links. |
| `GET` | `/api/v1/integrations/github/metrics` | Return integration and review aggregates. |
| `POST` | `/api/v1/integrations/github/runs/{run_id}/investigate?repository=owner/repo` | Start an investigation manually. |

Duplicate imports are idempotent and return the existing incident/run linkage.
Successful or unsupported webhook events are acknowledged without incident
creation.

## Database

Migration `010_github_workflow_integration.sql` adds:

- `github_workflow_runs`: run identity and metadata, incident link,
  investigation status, and optional RCA report link.
- `github_workflow_failures`: failure/job/step details and sanitized log
  excerpt, linked to run and incident.

Apply migrations 001 through 010 in numeric order. The migration has not been
validated against a live PostgreSQL instance as part of this release check.

## Configuration

```dotenv
AI_SRE_GITHUB_WEBHOOK_SECRET=
AI_SRE_GITHUB_TOKEN=
AI_SRE_GITHUB_AUTO_INVESTIGATE=false
```

- `AI_SRE_GITHUB_WEBHOOK_SECRET` is required for webhook processing. The
  endpoint fails closed when it is not configured.
- `AI_SRE_GITHUB_TOKEN` is optional and should have only the permissions
  required to read Actions jobs/logs.
- `AI_SRE_GITHUB_AUTO_INVESTIGATE` defaults to `false`.

Store secrets in the deployment secret manager; do not commit real values.

## UI

The Streamlit GitHub Integrations page provides manual import, run/failure
history, linked incidents, and manual investigation actions. The Evaluation
Dashboard includes imported run, investigation, and review outcome metrics.

## Compatibility

- Existing incident and RCA APIs remain in place.
- The existing RCA engine, validator, audit, retrieval, and persistence paths
  remain authoritative.
- Existing human review and evaluation workflows are reused.
- There are no changes to RCA report semantics by virtue of GitHub ingestion.

## Validation

Current repository validation:

- **332 passed, 1 skipped** across the test suite.
- Ruff and mypy passed.
- `git diff --check` passed.
- The skipped live end-to-end test requires PostgreSQL, ChromaDB, and Ollama.
- Live PostgreSQL migration execution and live GitHub Actions API retrieval
  were not performed.

These results indicate code/test status only. They are not a production
readiness or RCA accuracy claim.

## Known Limitations

- Investigation defaults to manual to keep model execution operator-controlled.
- Optional GitHub log access depends on repository permissions and API
  availability.
- Failure-message redaction covers common credential patterns; it is not a
  substitute for data classification and a comprehensive secret-scanning
  policy.
- The integration metrics are persisted-data aggregates, not service
  availability telemetry.
- Representative workflow failures and real-incident RCA quality have not
  been evaluated on a curated corpus.
- Production authentication/authorization, rate controls, retention policy,
  deployment hardening, and operational SLOs require separate work.

## Example

Illustrative only:

```text
workflow_run completed with failure
  -> signature verified
  -> repository/run identity recorded
  -> P3 incident created or reused
  -> failed job evidence indexed
  -> operator starts investigation
  -> CI/CD specialist returns source-linked test/build findings
  -> shared RCA engine generates a structured report
  -> existing validator accepts, retries, or marks degraded
  -> reviewer approves, rejects, or modifies
```

The actual RCA depends on the imported evidence and is not predetermined by
the integration.
