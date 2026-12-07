# Evaluation & Observability Dashboard

The Streamlit **Evaluation Dashboard** consumes
`GET /api/v1/dashboard/evaluation`. The endpoint returns aggregates from
PostgreSQL; it does not change RCA generation, validation, or review behavior.

## Metric definitions

| Section | Source | Definition |
|---|---|---|
| RCA statistics | `rca_reports` | Total reports; validated reports are completed and non-degraded; fallback rate is degraded reports divided by all reports. |
| Human review | `incident_review_feedback` | Approve, reject, and modify action counts divided by all recorded review actions. |
| RCA quality | `rca_reports` | Confidence grouped into fixed 0.20-wide bands; severity counts; top 10 normalized root-cause labels. |
| Agent participation | `agentic_investigation_traces` | Count and proportion of tracked investigations containing each graph role. |
| Agent routing | `agentic_investigation_traces` | Number of times each specialist, including the CI/CD Agent, was selected by routing. |
| Multi-agent investigations | `agentic_investigation_traces` | Tracked investigations in which more than one specialist was selected. |
| Benchmark | No runtime result source | Status stays pending; counts and coverage are null rather than inferred from RCA validations or pytest results. |
| Audit | `rca_validation_audit` | Validation failures count failed-rule rows; retry count is the maximum recorded attempt per report minus its first attempt; retry rate is the proportion of reports with retries. |

Empty report and review collections produce zero rates. LangGraph aggregates
begin with migration 008; earlier agentic reports are not backfilled. The
dashboard reports this tracking boundary. The metrics are persistence-backed
application aggregates, not production Prometheus/Grafana telemetry.

## Example response

```json
{
  "rca_statistics": {
    "total_reports": 12,
    "validated_reports": 9,
    "degraded_reports": 3,
    "fallback_rate": 0.25
  },
  "human_review_metrics": {
    "total_reviews": 8,
    "approved_count": 5,
    "rejected_count": 1,
    "modified_count": 2,
    "approval_rate": 0.625,
    "rejection_rate": 0.125,
    "modification_rate": 0.25
  },
  "langgraph_metrics": {
    "tracked_investigations": 7,
    "multi_agent_investigation_count": 2
  },
  "benchmark_metrics": {
    "status": "pending",
    "pass_count": 0,
    "partial_pass_count": 0,
    "pending_count": null,
    "coverage_percentage": null
  }
}
```

The response also includes confidence/severity/root-cause distributions,
per-agent participation and routing frequencies, common rejection rules,
validation failure counts, and retry details.

Apply migrations 001–008 in numeric order for the Evaluation Dashboard. The
v1.8 corpus page additionally requires migration 009. GitHub Actions
integration requires migration 010. Neither operation requires changes to the
RCA engine.

## v2.0.0 GitHub Actions Integration Metrics

The Evaluation Dashboard and GitHub Integrations page read
`GET /api/v1/integrations/github/metrics`:

| Metric | Definition |
|---|---|
| GitHub-created runs | Count of persisted workflow run records. |
| Linked incidents | Count of distinct operational incidents linked to imported runs. |
| Investigation attempts | Runs whose investigation status is `running`, `succeeded`, or `failed`. |
| Investigation success rate | Successful investigations divided by investigation attempts; `null` when no attempt exists. |
| Review outcomes | Review records linked through the incident IDs of GitHub-created runs. |
| Approval/rejection/modification rates | Corresponding human review action counts divided by all linked review records; `null` when there are no reviews. |

These are database-backed evaluation aggregates, not GitHub Actions service
availability or production telemetry. Auto-investigation is disabled by
default; only explicitly attempted investigations contribute to the success
denominator. Review notes and log contents are never included in the metrics
response.

Workflow log excerpts are retrieved from the GitHub Actions API only when
`AI_SRE_GITHUB_TOKEN` is configured with appropriate Actions read permission.
Manual imports may include a log snippet directly. Both paths apply size
limits and redact common token/credential patterns before storing incident
evidence. Signed webhooks require `AI_SRE_GITHUB_WEBHOOK_SECRET`.

The Streamlit GitHub Integrations page presents repositories, workflows, run
history, last failures, created incidents, and manual investigation actions.
The evaluation section summarizes imported runs, linked incidents,
investigation success, and reviewer outcomes.

Example metrics response:

```json
{
  "imported_runs": 12,
  "linked_incidents": 12,
  "investigation_attempts": 8,
  "successful_investigations": 7,
  "investigation_success_rate": 0.875,
  "review_count": 5,
  "approved_reviews": 3,
  "rejected_reviews": 1,
  "modified_reviews": 1,
  "approval_rate": 0.6,
  "rejection_rate": 0.2,
  "modification_rate": 0.2
}
```

## v1.5.0 Review Intelligence

The dashboard's Review Intelligence section compares a modified review
snapshot to the original immutable report. Text root cause and impact
comparisons are case- and surrounding-whitespace-insensitive. Consequence
claims are compared as sorted claim lists; recommendation lists are compared
as JSON arrays, including order. A corrected review is a modified review with
at least one changed tracked field. Reviewer correction rate is corrected
reviews divided by all modified reviews; with no modifications, it is zero.

Most modified root causes lists corrected-to root-cause labels. Most modified
severity levels lists `generated → reviewed` transitions. The "Most Rejected
RCA Categories" chart counts distinct evidence categories appearing in the
generated report for rejected reviews. Rejection records do not contain a
field-specific reason, so this is report-category context, not a causal claim
about why a reviewer rejected the RCA.

Weekly trends are grouped by the PostgreSQL week boundary and show counts of
approved and modified review actions. Review rate denominator is all review
actions, matching v1.3.0.

`GET /api/v1/review-rca/intelligence` returns these aggregates.
`GET /api/v1/review-rca/dataset?limit=500&cursor=...` returns a page of
records with `generated_rca`, `reviewed_rca`, `approval_status`, and
`reviewed_at`; follow `next_cursor` until null to retrieve all pages. The Streamlit download
exports the current page as JSONL. Dataset snapshots include RCA claims and
fields but omit report/incident identifiers, reviewer notes, and evidence
source IDs. No schema change is needed; source data comes from
`rca_reports` and `incident_review_feedback`.

These are retrospective evaluation insights. They are not automatically
applied as model training, prompt updates, or RCA/validator behavior changes.

## v1.6.0 Evaluation Dataset Management

The Evaluation Dataset page is the managed explorer for persisted review
samples. `GET /api/v1/evaluation/dataset` returns generated and reviewed RCA,
review status, and review timestamp. Query parameters support free-text search
over generated/reviewed RCA content; review-status and generated-severity
filters; evidence-category filtering; sort by review timestamp, severity, root
cause, confidence, or review status; and page/page-size pagination. Sort
columns and directions are allow-listed by the API.

`GET /api/v1/evaluation/stats` returns total, approved, modified, and rejected
sample counts; action rates use all persisted review actions as the
denominator. Top Corrections are root-cause labels changed in modified
snapshots. Most Modified RCA Categories count changed tracked fields (root
cause, impact, consequences, severity, and recommendations), ordered by
frequency. These categories describe what was edited, not why a reviewer
acted.

The dataset page exports the **current filtered page** as JSON, JSONL, or CSV.
CSV stores each RCA snapshot as a JSON string so nested RCA structure is
preserved. Existing review/report persistence is reused; no migration is
required. Exported snapshots exclude IDs, reviewer notes, and evidence source
IDs. The Evaluation Dashboard shows dataset counts, rates, and correction
charts, with the full explorer available in the Evaluation Dataset page.

## v1.7.0 Ground Truth Evaluation

The Evaluation Quality page and dashboard scorecards compare each immutable
generated report with its reviewer decision:

- **Approved:** the generated report is the reviewer-accepted version.
- **Modified:** the persisted reviewer RCA snapshot is the reviewed version.
- **Rejected without a correction:** reviewed RCA and field comparisons are
  `null`; these samples do not imply that the generated RCA is correct or
  identify a corrected answer.

Root-cause, severity, and impact accuracy count normalized case-insensitive,
trimmed exact matches over eligible samples with both values present.
Consequence accuracy compares normalized, case-insensitive sets of claims,
ignoring order. Recommendation Acceptance Rate is the number of distinct
generated recommendations present in the reviewed version divided by the
number of distinct generated recommendations across eligible samples. It is
unavailable when there are no generated recommendations. Action rates use all
review actions; field accuracy excludes rejected reviews without ground truth.

Overall Accuracy is the macro-average of available root-cause, severity,
impact, consequence, and recommendation-acceptance scores. Category scores
include their numerator and denominator; recommendation denominators count
recommendation items, while other category denominators count RCA samples.
Top Modified Categories counts modified review records with a difference in
each tracked field. Weekly accuracy trends use the same available-category
macro-average and the review timestamp's Monday-starting week.

`GET /api/v1/evaluation/metrics` returns scorecards, category accuracy, top
modified categories, action rates, and weekly trends.
`GET /api/v1/evaluation/comparison?limit=100&cursor=...` returns paginated
generated/reviewed versions with status, timestamp, field comparisons, and
recommendation acceptance. Approved and modified versions are sourced from
`rca_reports` and `incident_review_feedback`; comparisons are calculated as a
read model rather than stored redundantly. No database migration or changes
to RCA generation or validation are required.

Example metrics:

```json
{
  "total_reviews": 3,
  "evaluated_samples": 2,
  "root_cause_accuracy": 0.5,
  "severity_accuracy": 1.0,
  "impact_accuracy": 0.5,
  "consequence_accuracy": 1.0,
  "recommendation_acceptance_rate": 0.75,
  "overall_accuracy": 0.75,
  "approval_rate": 0.3333,
  "modification_rate": 0.3333,
  "rejection_rate": 0.3333
}
```

Example comparison page (IDs and reviewer notes are intentionally omitted):

```json
{
  "items": [
    {
      "approval_status": "modified",
      "reviewed_at": "2026-12-01T10:00:00Z",
      "generated_rca": {"root_cause": "Disk exhaustion", "severity": "P2"},
      "reviewed_rca": {"root_cause": "Disk quota exhausted", "severity": "P1"},
      "field_comparison": {
        "root_cause": false,
        "severity": false,
        "impact": true,
        "consequences": true,
        "recommendations": true
      },
      "recommendation_acceptance": 1.0
    },
    {
      "approval_status": "rejected",
      "reviewed_at": "2026-12-01T11:00:00Z",
      "generated_rca": {"root_cause": "Unverified cause"},
      "reviewed_rca": null,
      "field_comparison": {
        "root_cause": null,
        "severity": null,
        "impact": null,
        "consequences": null,
        "recommendations": null
      },
      "recommendation_acceptance": null
    }
  ],
  "next_cursor": null
}
```

## v1.8.0 Real Incident Corpus

The Incident Corpus page manages external or curated incident labels in
`real_incident_corpus`. Each item records its source and external ID, title,
optional context, and expected root cause, severity, impact, and consequence
labels. An optional `report_id` joins the corpus label to an immutable
`rca_reports` version. The latest review action is read from
`incident_review_feedback`: approved uses the generated report as reviewed,
modified uses the stored reviewer snapshot, and rejected has no reviewed RCA.

The API supports `GET /api/v1/corpus` with search, severity/source/link
filters and page pagination; `POST /api/v1/corpus` to create; and
`PUT /api/v1/corpus/{corpus_id}` to update. `POST /api/v1/corpus/import`
accepts validated batches of up to 500 entries and inserts the complete batch
in a single transaction. The Streamlit page imports UTF-8 JSON arrays, JSONL,
and CSV. CSV `expected_consequences` accepts either a JSON array or
semicolon-separated values.

`GET /api/v1/corpus/metrics` reports total, linked, and evaluated incidents;
field accuracies; corpus accuracy; and generated/reviewed and
reviewed/ground-truth agreement. Root-cause, severity, and impact use
trimmed, case-insensitive exact comparison. Consequences compare as
case-insensitive sets, ignoring order. Each field rate is the number of
matches divided by the number of linked reports with both corresponding
values present. Corpus accuracy is the macro-average of the available four
field rates. Missing values are excluded, and a metric with no eligible
comparisons is `null`, not zero. Agreement rates use the same available-field
macro-average over records with both snapshots. Approved records compare
identically by design because approval accepts the generated snapshot.

Migration **009** creates the corpus table and report-link indexes. Corpus
records are separate from operational incidents, and the feature is
observational: corpus labels never alter generation, validation, persistence,
or reviewer feedback.

Example metrics:

```json
{
  "total_incidents": 20,
  "linked_incidents": 12,
  "evaluated_incidents": 12,
  "corpus_accuracy": 0.75,
  "root_cause_accuracy": 0.67,
  "severity_accuracy": 0.83,
  "impact_accuracy": 0.75,
  "consequence_accuracy": 0.75,
  "generated_reviewed_agreement_rate": 0.92,
  "reviewed_ground_truth_agreement_rate": 0.83
}
```
