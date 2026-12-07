# Known Limitations

AI SRE Copilot is a portfolio-quality AI Engineering project. It is not
production-certified. RCA results are advisory and require human review.

## Evaluation and Data

- **No real-corpus evaluation:** Current scenario regressions use deterministic
  fixtures or mocks, not a representative, independently labeled
  real-incident corpus.
- **No measured RCA accuracy:** Root-cause, severity, and recommendation
  accuracy have no independently labeled denominator or reported score.
- **No retrieval precision/recall metrics:** Retrieval hit@k, precision, and
  recall have not been evaluated against a fixed relevance-labeled dataset.
- **Incomplete knowledge coverage:** The root-cause and canonical evidence
  classifiers cover a finite set of known patterns and may miss novel,
  ambiguous, or differently worded failure modes.
- **Recommendation quality is unmeasured:** Recommendations are template- or
  candidate-guided suggestions; their usefulness and safety have not been
  scored across incidents.

## Operations and Reliability

- **No production deployment validation:** The project has not been certified
  through a production deployment, availability target, or recovery exercise.
- **No latency SLAs:** End-to-end latency and throughput targets have not been
  established or measured.
- **No production observability:** Production-grade metrics, tracing, alerting,
  and operational dashboards have not been validated as a complete service
  capability. The v1.4.0 Evaluation Dashboard aggregates persisted RCA,
  review, trace, and validation audit records; it is not real-time
  Prometheus/Grafana telemetry.
- **LangGraph metric history begins at migration 008:** Earlier investigations
  are not backfilled, so participation and routing counts represent only
  investigations recorded after the migration.
- **Benchmark dashboard is pending:** Benchmark-run statuses and coverage are
  unavailable because no runtime benchmark results source has been configured.
- **Model variability:** Local model behavior depends on model version,
  configuration, prompts, and hardware; reproducibility requires pinning and
  recording those inputs.
- **Advisory output only:** The system does not execute remediation. Responders
  must review reports and choose any action.
- **Human edits are not revalidated:** Modified RCA snapshots are separate
  reviewer records. They do not update the generated report or pass through the
  RCA validator; reviewers must assess their content independently.
- **Review rates are action rates:** Approval, rejection, and modification
  rates are proportions of recorded review actions, not report-level
  acceptance rates or measured RCA accuracy. Reviewer identity is not captured.
- **Finite evidence context:** RCA quality depends on the relevance,
  completeness, and quality of uploaded and retrieved evidence.

## Release Interpretation

The `v1.4.0` prototype is for public portfolio showcase and review.
Passing tests and scenario fixtures do not imply production readiness or
measured accuracy. Stable `v1.1.0` should wait for a versioned real-incident
corpus, predefined acceptance thresholds, and repeatable benchmark results.
