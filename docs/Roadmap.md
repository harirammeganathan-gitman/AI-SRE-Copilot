# Roadmap

This roadmap describes intended work, not current functionality or delivery
commitments.

## v1.1.0 - Benchmark and Evaluation Expansion

- Expand the deterministic scenario benchmark.
- Establish a versioned, appropriately curated real-incident corpus.
- Define evaluation protocols and acceptance thresholds before scoring.
- Report root-cause and severity metrics, recommendation review, validation
  false-accept/false-reject behavior, retrieval metrics, and end-to-end latency.
- Use results to review readiness for a stable `v1.1.0` release.

## v1.2.0 - LangGraph Multi-Agent Investigation

Explore bounded, reviewable agent roles with explicit handoffs:

- **Supervisor Agent:** orchestrates investigation steps and tool boundaries.
- **Knowledge Agent:** retrieves relevant runbooks and operational knowledge.
- **Log Analysis Agent:** extracts and correlates log evidence.
- **RCA Agent:** forms source-grounded cause and impact hypotheses.
- **Validation Agent:** checks evidence, citations, and consistency before
  returning findings.

These are planned roles, not components in the current implementation.

## v1.3.0 - Incident Classification and Feedback

- Incident classification to organize and route investigations.
- Severity prediction evaluated against deterministic baselines.
- Responder feedback loops for reviewing findings and measuring changes.

## Release Discipline

Each milestone should preserve human review, explicit uncertainty, evidence
provenance, and documented evaluation limits. Production deployment work
requires separate security, reliability, and operations planning.
