from dataclasses import replace
from uuid import uuid4

import pytest

from backend.app.application.dto.rag import RagSearchResult
from backend.app.application.dto.rca import (
    RcaGeneratedContent,
    RcaGeneratedEvidence,
    RootCauseCandidate,
)
from backend.app.application.services.rca_canonical_evidence_classifier import (
    RcaCanonicalEvidenceClassifier,
)
from backend.app.application.services.rca_validator import RcaValidationError, RcaValidator
from backend.app.application.services.root_cause_classifier import RootCauseClassifier
from backend.app.application.services.severity_classifier import Severity, SeverityClassifier
from backend.app.domain.value_objects.evidence import EvidenceReference
from backend.app.domain.value_objects.rca_evidence import RcaEvidenceCategory

_CASES = (
    (
        "Connection pool exhausted. Database connection failed. "
        "Requests failed. Severity P2.",
        "Database Connection Pool Exhaustion",
        "Service unavailable",
        None,
        {"canonical_impact"},
    ),
    (
        "DNS lookup failed. Hostname not resolved. Database connection failed. "
        "Requests failed. Severity P2.",
        "DNS Resolution Failure",
        "Database connection failed",
        "Service unavailable",
        {"canonical_root_cause", "canonical_consequence"},
    ),
    (
        "No space left on device. Failed to write transaction log. "
        "Requests failed. Severity P2.",
        "Disk Capacity Exhaustion",
        "Database unavailable",
        None,
        {"canonical_root_cause", "canonical_impact"},
    ),
    (
        "Image not found in registry. ImagePullBackOff. Requests failed. Severity P2.",
        "Container Image Unavailable in Registry",
        "Deployment unavailable",
        "Deployment blocked",
        {"canonical_root_cause", "canonical_impact", "canonical_consequence"},
    ),
    (
        "CrashLoopBackOff. Requests failed. Severity P2.",
        "Container Crash Loop",
        "Application unavailable",
        "Service disruption",
        {"canonical_root_cause", "canonical_impact", "canonical_consequence"},
    ),
    (
        "OOMKilled. Requests failed. Severity P2.",
        "Memory Exhaustion",
        "Service degradation",
        "Pod restart",
        {"canonical_root_cause", "canonical_impact", "canonical_consequence"},
    ),
    (
        "SSL certificate expired. TLS handshake failed. Client connection rejected. "
        "Requests failed. Severity P2.",
        "Expired SSL Certificate",
        "Secure connections unavailable",
        "Client connection rejected",
        {"canonical_impact"},
    ),
    (
        "CPU Usage 95%. Request timeout. High response latency. "
        "Requests failed. Severity P2.",
        "CPU Resource Saturation",
        "Service degradation",
        "User experience degradation",
        {"canonical_root_cause", "canonical_impact", "canonical_consequence"},
    ),
    (
        "CrashLoopBackOff. Container exited with code 1. Missing environment variable. "
        "Requests failed. Severity P2.",
        "Container Crash Loop",
        "Application unavailable",
        "Repeated container restart",
        {"canonical_root_cause", "canonical_impact", "canonical_consequence"},
    ),
)


def _case(
    excerpt: str,
    root_cause: str,
    impact: str,
    consequence: str | None,
    *,
    severity: Severity = "P2",
    include_severity_evidence: bool = True,
) -> tuple[RagSearchResult, RcaGeneratedContent, tuple[RootCauseCandidate, ...]]:
    source_id = str(uuid4())
    source = EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=source_id,
        title="benchmark.log",
        source_uri=None,
        excerpt=excerpt,
        source_file="benchmark.log",
        start_line=1,
        end_line=1,
    )
    retrieval = RagSearchResult(
        query="Why did production fail?",
        context=f"[Source 1]\n{excerpt}",
        sources=(source,),
    )
    evidence = [
        RcaGeneratedEvidence(
            category="root_cause",
            claim=root_cause,
            source_ids=[source_id],
        ),
        RcaGeneratedEvidence(
            category="impact",
            claim=impact,
            source_ids=[source_id],
        ),
    ]
    if consequence is not None:
        evidence.append(
            RcaGeneratedEvidence(
                category="consequence",
                claim=consequence,
                source_ids=[source_id],
            )
        )
    if include_severity_evidence:
        evidence.append(
            RcaGeneratedEvidence(
                category="severity",
                claim=f"Severity {severity}.",
                source_ids=[source_id],
            )
        )
    content = RcaGeneratedContent(
        severity=severity,
        root_cause=root_cause,
        evidence=evidence,
        impact=impact,
        recommendations=["Inspect the affected component and verify its health."],
        preventive_actions=["Monitor the failure signal and alert before service impact."],
        confidence_score=0.82,
        limitations=[],
    )
    return retrieval, content, RootCauseClassifier().classify(retrieval.sources)


@pytest.mark.parametrize(
    ("excerpt", "root_cause", "impact", "consequence"),
    [
        (
            "DNS lookup failed. Database connection failed.",
            "DNS Resolution Failure",
            "Database connection failed",
            None,
        ),
        (
            "No space left on device. Failed to write transaction log.",
            "Disk Capacity Exhaustion",
            "Database unavailable",
            None,
        ),
        (
            "Image not found in registry. ImagePullBackOff.",
            "Container Image Unavailable in Registry",
            "Deployment unavailable",
            "Deployment blocked",
        ),
    ],
)
def test_classifier_severity_benchmark_regressions(
    excerpt: str,
    root_cause: str,
    impact: str,
    consequence: str | None,
) -> None:
    retrieval, content, root_candidates = _case(
        excerpt,
        root_cause,
        impact,
        consequence,
        include_severity_evidence=False,
    )
    validator = RcaValidator()

    support_details = validator.validate(
        content,
        retrieval,
        root_cause_candidates=root_candidates,
    )

    assert content.severity == "P2"
    assert validator.recommend_classifier_severity(
        content,
        retrieval,
        root_candidates,
    ) == "P2"
    assert validator.calculate_consistency_score(
        content,
        retrieval,
        root_cause_candidates=root_candidates,
    ) == 100
    assert support_details


def test_benchmark_rejects_unverified_severity_recommendation() -> None:
    retrieval, content, root_candidates = _case(
        "DNS lookup failed. Database connection failed.",
        "DNS Resolution Failure",
        "Database connection failed",
        None,
        include_severity_evidence=False,
    )
    tampered_candidate = replace(root_candidates[0], recommended_severity="P1")
    validator = RcaValidator()

    assert validator.recommend_classifier_severity(
        content,
        retrieval,
        [tampered_candidate],
    ) is None
    with pytest.raises(RcaValidationError) as error:
        validator.validate(
            content,
            retrieval,
            root_cause_candidates=[tampered_candidate],
        )
    assert error.value.rule == "severity.matches_retrieved_evidence"


def test_partial_production_outage_benchmark_preserves_unknown_root_cause() -> None:
    source_id = str(uuid4())
    excerpt = (
        "Critical production outage. Gateway returning HTTP 503. "
        "Payment service unavailable."
    )
    source = EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=source_id,
        title="production-outage.log",
        source_uri=None,
        excerpt=excerpt,
        source_file="production-outage.log",
        start_line=1,
        end_line=1,
    )

    root_cause_candidates = RootCauseClassifier().classify([source])
    canonical_candidates = RcaCanonicalEvidenceClassifier().classify([source])
    mapped_outcomes = {
        (candidate.category, candidate.canonical_claim)
        for candidate in canonical_candidates
    }

    assert root_cause_candidates == ()
    assert ("impact", "User-facing outage") in mapped_outcomes
    assert ("consequence", "Service disruption") in mapped_outcomes
    assert SeverityClassifier().classify([excerpt]) == "P1"
    assert all(
        candidate.source_id == source_id
        and candidate.supporting_quote in excerpt
        for candidate in canonical_candidates
    )


@pytest.mark.parametrize(
    ("excerpt", "root_cause", "impact", "consequence", "expected_support"),
    _CASES,
)
def test_canonical_impact_and_consequence_benchmark_regressions(
    excerpt: str,
    root_cause: str,
    impact: str,
    consequence: str | None,
    expected_support: set[str],
) -> None:
    retrieval, content, root_candidates = _case(
        excerpt,
        root_cause,
        impact,
        consequence,
    )
    validator = RcaValidator()

    support_details = validator.validate(
        content,
        retrieval,
        root_cause_candidates=root_candidates,
    )

    assert expected_support <= {detail.support_type for detail in support_details}
    for detail in support_details:
        if detail.support_type.startswith("canonical_"):
            assert detail.source_id == retrieval.sources[0].chunk_id
            assert detail.source_quote in retrieval.sources[0].excerpt
            assert detail.validated_claim
    assert (
        validator.calculate_consistency_score(
            content,
            retrieval,
            root_cause_candidates=root_candidates,
        )
        == 100
    )


@pytest.mark.parametrize(
    ("category", "claim", "impact_summary"),
    [
        ("impact", "Total system outage", "Total system outage"),
        ("consequence", "All customer data was lost", "Service degradation"),
    ],
)
def test_benchmark_rejects_outcome_claim_without_quote_or_mapping(
    category: RcaEvidenceCategory,
    claim: str,
    impact_summary: str,
) -> None:
    retrieval, content, root_candidates = _case(
        "No space left on device. Failed to write transaction log. "
        "Requests failed. Severity P2.",
        "Disk Capacity Exhaustion",
        "Database unavailable",
        None,
    )
    content.evidence.insert(
        2,
        RcaGeneratedEvidence(
            category=category,
            claim=claim,
            source_ids=[retrieval.sources[0].chunk_id],
        ),
    )
    if category == "impact":
        content.impact = impact_summary

    with pytest.raises(RcaValidationError) as error:
        RcaValidator().validate(
            content,
            retrieval,
            root_cause_candidates=root_candidates,
        )

    assert error.value.category == "citation_validation"
    assert error.value.rule == "citations.claim_quotes_source"
    assert {
        detail.support_type for detail in error.value.support_details
    } >= {"canonical_root_cause", "canonical_impact"}
