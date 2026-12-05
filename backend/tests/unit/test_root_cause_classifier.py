from uuid import uuid4

import pytest

from backend.app.application.services.rca_action_generator import are_action_items_specific
from backend.app.application.services.root_cause_classifier import RootCauseClassifier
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
    ("excerpt", "category", "root_cause", "quote"),
    [
        (
            "ERROR: No space left on device",
            "Storage Failure",
            "Disk Capacity Exhaustion",
            "No space left on device",
        ),
        (
            "Image not found in registry: payments/api:latest",
            "Deployment Failure",
            "Container Image Unavailable in Registry",
            "Image not found in registry",
        ),
        (
            "Warning: ImagePullBackOff",
            "Kubernetes Failure",
            "Container Image Retrieval Failure",
            "ImagePullBackOff",
        ),
        (
            "Failed to pull image payments/api:latest",
            "Kubernetes Failure",
            "Container Image Retrieval Failure",
            "Failed to pull image",
        ),
        (
            "DNS lookup failed for api.internal",
            "Network Failure",
            "DNS Resolution Failure",
            "DNS lookup failed",
        ),
        (
            "java.lang.OutOfMemoryError: Java heap space",
            "Memory Failure",
            "Memory Exhaustion",
            "OutOfMemoryError",
        ),
        (
            "Pod entered CrashLoopBackOff",
            "Kubernetes Failure",
            "Container Crash Loop",
            "CrashLoopBackOff",
        ),
        (
            "Container exited with code 1",
            "Kubernetes Failure",
            "Container Crash Loop",
            "Container exited with code 1",
        ),
        (
            "Missing environment variable: DATABASE_URL",
            "Kubernetes Failure",
            "Container Crash Loop",
            "Missing environment variable",
        ),
        (
            "ERROR SSL certificate expired",
            "Security Failure",
            "Expired SSL Certificate",
            "SSL certificate expired",
        ),
        (
            "Certificate expired",
            "Security Failure",
            "Expired SSL Certificate",
            "Certificate expired",
        ),
        (
            "x509 certificate expired",
            "Security Failure",
            "Expired SSL Certificate",
            "x509 certificate expired",
        ),
        (
            "CPU Usage 95%",
            "Resource Saturation",
            "CPU Resource Saturation",
            "CPU Usage 95%",
        ),
        (
            "CPU Usage 100%",
            "Resource Saturation",
            "CPU Resource Saturation",
            "CPU Usage 100%",
        ),
        (
            "CPU throttling detected",
            "Resource Saturation",
            "CPU Resource Saturation",
            "CPU throttling",
        ),
        (
            "ERROR connection pool exhausted",
            "Database Failure",
            "Database Connection Pool Exhaustion",
            "connection pool exhausted",
        ),
        (
            "permission denied while reading secret",
            "Security Failure",
            "Access Authorization Failure",
            "permission denied",
        ),
    ],
)
def test_classifies_known_operational_root_causes(
    excerpt: str,
    category: str,
    root_cause: str,
    quote: str,
) -> None:
    source = _source(excerpt)

    candidates = RootCauseClassifier().classify([source])

    assert len(candidates) == 1
    assert candidates[0].category == category
    assert candidates[0].root_cause == root_cause
    assert candidates[0].supporting_quote == quote
    assert candidates[0].source_id == source.chunk_id
    assert candidates[0].severity_suggestion
    assert are_action_items_specific(candidates[0].recommendation_templates)
    assert are_action_items_specific(candidates[0].preventive_action_templates)


def test_does_not_infer_a_root_cause_from_generic_health_warnings() -> None:
    candidates = RootCauseClassifier().classify(
        [
            _source(
                "Application started. Health check passed. "
                "Response latency increased slightly. CPU usage fluctuating."
            )
        ]
    )

    assert candidates == ()


@pytest.mark.parametrize(
    ("excerpt", "root_cause"),
    [
        ("No space left on device", "Disk Capacity Exhaustion"),
        ("OOMKilled", "Memory Exhaustion"),
        ("DNS lookup failed", "DNS Resolution Failure"),
        (
            "Image not found in registry",
            "Container Image Unavailable in Registry",
        ),
        ("ImagePullBackOff", "Container Image Retrieval Failure"),
        ("SSL certificate expired", "Expired SSL Certificate"),
        ("Certificate expired", "Expired SSL Certificate"),
        ("CPU Usage 95%", "CPU Resource Saturation"),
        ("CPU throttling", "CPU Resource Saturation"),
        ("CrashLoopBackOff", "Container Crash Loop"),
        ("Container exited with code 1", "Container Crash Loop"),
        ("Missing environment variable", "Container Crash Loop"),
    ],
)
def test_classifies_structured_p2_recommendation(
    excerpt: str,
    root_cause: str,
) -> None:
    candidates = RootCauseClassifier().classify([_source(excerpt)])

    assert len(candidates) == 1
    assert candidates[0].root_cause == root_cause
    assert candidates[0].recommended_severity == "P2"


@pytest.mark.parametrize(
    "excerpt",
    [
        "TLS handshake failed. Client connection rejected.",
        "Certificate validation failed.",
        "Request timeout. High response latency.",
    ],
)
def test_does_not_infer_specific_root_cause_without_cause_evidence(
    excerpt: str,
) -> None:
    assert RootCauseClassifier().classify([_source(excerpt)]) == ()
