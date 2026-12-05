from uuid import uuid4

import pytest

from backend.app.application.dto.rca import CanonicalEvidenceCategory
from backend.app.application.services.rca_canonical_evidence_classifier import (
    RcaCanonicalEvidenceClassifier,
)
from backend.app.domain.value_objects.evidence import EvidenceReference


def _source(excerpt: str) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=str(uuid4()),
        title="incident.log",
        source_uri=None,
        excerpt=excerpt,
        source_file="incident.log",
        start_line=1,
        end_line=1,
    )


@pytest.mark.parametrize(
    ("category", "quote", "canonical_claim"),
    [
        ("impact", "Database connection failed", "Service unavailable"),
        ("impact", "Database unavailable", "Service unavailable"),
        ("impact", "Connection pool exhausted", "Service degradation"),
        ("impact", "DNS lookup failed", "Service unavailable"),
        ("impact", "Hostname not resolved", "Service unavailable"),
        ("impact", "Database unavailable", "Service unavailable"),
        ("impact", "Payment service unavailable", "User-facing outage"),
        ("impact", "User service unavailable", "User-facing outage"),
        ("impact", "Inventory service unavailable", "User-facing outage"),
        ("impact", "TLS handshake failed", "Secure connections unavailable"),
        ("impact", "Certificate validation failed", "Secure connections unavailable"),
        ("impact", "Client connection rejected", "Secure service unavailable"),
        ("impact", "Failed to write transaction log", "Database unavailable"),
        ("impact", "Image pull failure", "Deployment unavailable"),
        ("impact", "CrashLoopBackOff", "Application unavailable"),
        ("impact", "Container exited with code 1", "Application unavailable"),
        ("impact", "OOMKilled", "Service degradation"),
        ("impact", "CPU saturation", "Service degradation"),
        ("impact", "CPU Usage 95%", "Service degradation"),
        ("impact", "CPU Usage 100%", "Service degradation"),
        ("impact", "CPU throttling", "Service degradation"),
        ("consequence", "DNS lookup failed", "Service unavailable"),
        ("consequence", "Database unavailable", "Request processing failure"),
        ("consequence", "ImagePullBackOff", "Deployment blocked"),
        ("consequence", "CrashLoopBackOff", "Service disruption"),
        ("consequence", "Gateway returning HTTP 503", "Service disruption"),
        ("consequence", "CrashLoopBackOff", "Repeated container restart"),
        ("consequence", "OOMKilled", "Pod restart"),
        ("consequence", "Request timeout", "User-facing failure"),
        ("consequence", "High response latency", "User experience degradation"),
    ],
)
def test_classifies_only_declared_canonical_outcomes(
    category: CanonicalEvidenceCategory,
    quote: str,
    canonical_claim: str,
) -> None:
    source = _source(f"Observed: {quote}.")

    candidates = RcaCanonicalEvidenceClassifier().classify([source])

    matching = [
        candidate
        for candidate in candidates
        if candidate.category == category and candidate.canonical_claim == canonical_claim
    ]
    assert len(matching) == 1
    assert matching[0].supporting_quote == quote
    assert matching[0].source_id == source.chunk_id


def test_does_not_classify_generic_outage_language() -> None:
    candidates = RcaCanonicalEvidenceClassifier().classify(
        [_source("Production was impacted. Investigating the issue.")]
    )

    assert candidates == ()
