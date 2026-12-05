import re
from collections.abc import Sequence
from dataclasses import dataclass

from backend.app.application.dto.rca import (
    CanonicalEvidenceCandidate,
    CanonicalEvidenceCategory,
)
from backend.app.domain.value_objects.evidence import EvidenceReference


@dataclass(frozen=True, slots=True)
class _CanonicalEvidencePattern:
    category: CanonicalEvidenceCategory
    canonical_claim: str
    expression: re.Pattern[str]


_PATTERNS = (
    _CanonicalEvidencePattern(
        "impact",
        "Service unavailable",
        re.compile(
            r"\bdatabase connection failed\b|\bdatabase unavailable\b|"
            r"\bdns (?:lookup|resolution) failed\b|"
            r"\bhostname not resolved\b|\bDNS resolution failure\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "User-facing outage",
        re.compile(
            r"\b(?:payment|payments|user|inventory) service "
            r"(?:is )?unavailable\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Secure connections unavailable",
        re.compile(
            r"\bSSL certificate expired\b|\bTLS handshake failed\b|"
            r"\bcertificate validation failed\b|\bx509 certificate expired\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Secure service unavailable",
        re.compile(r"\bclient connection rejected\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Service degradation",
        re.compile(
            r"\bconnection pool exhausted\b|\bOOMKilled\b|"
            r"\bCPU (?:usage )?saturation\b|\bCPU (?:is )?saturated\b|"
            r"\bCPU\s+usage\s+(?:9[5-9]|100)(?:\.0+)?\s*%|"
            r"\bCPU\s+throttling\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Database unavailable",
        re.compile(
            r"\bfailed to write (?:the )?transaction log\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Deployment unavailable",
        re.compile(
            r"\bImagePullBackOff\b|\bErrImagePull\b|"
            r"\bimage pull failure\b|\bimage not found in (?:the )?registry\b|"
            r"\bfailed to pull (?:the )?(?:container )?image\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "impact",
        "Application unavailable",
        re.compile(
            r"\bCrashLoopBackOff\b|\bcontainer exited with code 1\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Service unavailable",
        re.compile(
            r"\bDNS (?:lookup|resolution) failed\b|"
            r"\bhostname not resolved\b|\bDNS resolution failure\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Request processing failure",
        re.compile(r"\bdatabase unavailable\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Deployment blocked",
        re.compile(r"\bImagePullBackOff\b|\bErrImagePull\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Service disruption",
        re.compile(
            r"\bCrashLoopBackOff\b|\bgateway (?:is )?returning HTTP 503\b|"
            r"\bgateway returned HTTP 503\b",
            re.IGNORECASE,
        ),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Repeated container restart",
        re.compile(r"\bCrashLoopBackOff\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "Pod restart",
        re.compile(r"\bOOMKilled\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "User-facing failure",
        re.compile(r"\brequest timeout\b|\brequest timed out\b", re.IGNORECASE),
    ),
    _CanonicalEvidencePattern(
        "consequence",
        "User experience degradation",
        re.compile(r"\bhigh response latency\b", re.IGNORECASE),
    ),
)


class RcaCanonicalEvidenceClassifier:
    def classify(
        self,
        sources: Sequence[EvidenceReference],
    ) -> tuple[CanonicalEvidenceCandidate, ...]:
        candidates: list[CanonicalEvidenceCandidate] = []
        seen: set[tuple[CanonicalEvidenceCategory, str, str]] = set()
        for pattern in _PATTERNS:
            for source in sources:
                match = pattern.expression.search(source.excerpt)
                key = (pattern.category, pattern.canonical_claim, source.chunk_id)
                if match is None or key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    CanonicalEvidenceCandidate(
                        category=pattern.category,
                        canonical_claim=pattern.canonical_claim,
                        supporting_quote=match.group(0),
                        source_id=source.chunk_id,
                    )
                )
        return tuple(candidates)
