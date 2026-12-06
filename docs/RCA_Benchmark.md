# RCA Benchmark Report

**Release candidate:** `v1.1.0-rc.1`  
**Evaluation scope:** deterministic fixtures and focused regression tests  
**Real-corpus evaluation:** **PENDING**

## Status Definitions

- **PASS:** expected behavior for the scenario is covered by deterministic
  fixture-level regression tests. This is not a real-world accuracy claim.
- **PARTIAL PASS:** some expected behavior is exercised, but scenario coverage
  is incomplete or explicitly limited.
- **PENDING:** evaluation against a fixed, labeled real-incident corpus has
  not been performed.
- **FAIL:** required tested behavior fails. No scenario-level regression
  failure is reported in this review.

## Scenario Results

| Scenario | Status | Notes |
|---|---|---|
| Database Pool Exhaustion | PASS (fixture-level); real-corpus PENDING | Deterministic pool exhaustion and supported outcome behavior have regression coverage. |
| DNS Failure | PASS (fixture-level); real-corpus PENDING | DNS resolution classification, evidence support, and verified severity fallback behavior have fixture coverage. |
| Disk Full | PASS (fixture-level); real-corpus PENDING | Disk capacity classification and canonical evidence support have fixture coverage. |
| Docker Image Pull Failure | PASS (fixture-level); real-corpus PENDING | Image-unavailable classification, deployment impact, and verified severity fallback behavior have fixture coverage. |
| OOM Failure | PASS (fixture-level); real-corpus PENDING | Memory exhaustion classification and canonical outcome behavior have fixture coverage. |
| Insufficient Evidence | PASS (fixture-level); real-corpus PENDING | No-evidence and degraded paths preserve uncertainty, unknown severity, and no cause-specific recommendation. |
| Production Outage | PARTIAL PASS (fixture-level); real-corpus PENDING | Deterministic P1 impact classification is covered; the engine correctly leaves root cause undetermined without causal evidence. |
| CrashLoopBackOff | PARTIAL PASS (fixture-level); real-corpus PENDING | Classifier-backed cause and outcome behavior is covered on fixtures; breadth across workload variants is incomplete. |
| Certificate Expired | PARTIAL PASS (fixture-level); real-corpus PENDING | Explicit expiration evidence is required and covered; broad certificate and TLS failure cases have not been evaluated. |
| CPU Saturation | PARTIAL PASS (fixture-level); real-corpus PENDING | High CPU and degradation behavior is covered on fixtures; varied load and throttling cases remain unmeasured. |

## Summary

| Fixture-level status | Scenario count |
|---|---:|
| PASS | 6 |
| PARTIAL PASS | 4 |
| FAIL | 0 |
| Real-corpus PENDING | 10 |

The focused RCA regression command completed with **125 passed, 0 failed**.
That count represents tests across the selected unit suites; it is not 125
independent incidents and does not provide an accuracy score.

## Coverage and Measurement Gaps

| Measure | Status |
|---|---|
| Root-cause accuracy | PENDING - no independently labeled incident corpus |
| Severity accuracy | PENDING - no measured confusion matrix or scenario accuracy |
| Recommendation quality | PENDING - no incident-based usefulness or safety scoring |
| Validation false-accept / false-reject rates | PENDING - no independent labeled output set |
| Retrieval precision, recall, or hit@k | PENDING - no relevance-labeled retrieval set |
| Fallback frequency and quality | PENDING - behavior tests exist; real-incident rates are unknown |
| End-to-end latency and throughput | PENDING - no repeatable benchmark or latency SLA |

The test pass ratio is a regression-suite result, not an RCA accuracy score.

## Interpretation and Release Recommendation

Fixture-level PASS means tested behavior passed its deterministic regression;
it does not establish that the system diagnoses real incidents accurately.
The benchmark supports an AI Engineering portfolio **release candidate**,
not production certification.

**Recommendation:** GO WITH RELEASE CANDIDATE `v1.1.0-rc.1`. Stable
`v1.1.0` should wait for a versioned real-incident corpus, predefined
acceptance thresholds, and repeatable measurements.

See [Known Limitations](Known_Limitations.md) and
[Release Notes](Release_Notes_v1.1.0_rc1.md).
