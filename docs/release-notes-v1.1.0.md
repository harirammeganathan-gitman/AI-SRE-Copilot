# v1.1.0 Release Notes (Draft - Not Approved for Publication)

**Release recommendation:** NO-GO  
**Status:** Candidate notes only; do not tag or publish.

This draft refers to the stable `v1.1.0` release, not the `v1.1.0-rc.1`
pre-release. For the current showcase candidate, see
[v1.1.0-rc.1 Release Notes](Release_Notes_v1.1.0_rc1.md).

## Summary

The v1.1.0 candidate is focused on RCA engine validation and release readiness.
The existing engine includes retrieval-grounded RCA generation, deterministic
root-cause and severity classification, canonical evidence validation, report
persistence, and validation auditing.

## Validated behavior

- Focused deterministic RCA, validator, recommendation-generator, classifier,
  and fallback regressions completed: **125 passed, 0 failed**.
- Evidence validation rejects unsupported claims and invalid citations.
- No-evidence and exhausted-retry paths return explicitly conservative or
  degraded reports rather than asserting an unsupported cause.
- Cause-specific recommendations are withheld when the root cause is
  undetermined.

## Known limitations

- The scenario suite is not a fixed real-incident corpus and does not provide
  root-cause, severity, recommendation, or fallback accuracy scores.
- Retrieval hit@k, end-to-end latency, and false-positive/negative rates remain
  unmeasured.
- The benchmark summary is **PARTIAL PASS**; all ten scenarios still require
  end-to-end real-corpus evaluation.

## Release gate

**NO-GO for v1.1.0.** Do not create the `v1.1.0` tag or publish these notes as a
GitHub release until the outstanding benchmark gaps documented in
[`RCA_Benchmark.md`](RCA_Benchmark.md) have been closed and reviewed.
