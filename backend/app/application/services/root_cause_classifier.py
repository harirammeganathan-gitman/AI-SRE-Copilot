import re
from collections.abc import Sequence
from dataclasses import dataclass

from backend.app.application.dto.rca import RootCauseCandidate, RootCauseCategory
from backend.app.domain.value_objects.evidence import EvidenceReference


@dataclass(frozen=True, slots=True)
class _RootCausePattern:
    category: RootCauseCategory
    root_cause: str
    expression: re.Pattern[str]
    severity_suggestion: str
    recommendation_templates: tuple[str, ...]
    preventive_action_templates: tuple[str, ...]


_PATTERNS = (
    _RootCausePattern(
        "Database Failure",
        "Database Connection Pool Exhaustion",
        re.compile(r"\bconnection pool exhausted\b", re.IGNORECASE),
        "P2 if connection failures or service impact are confirmed.",
        (
            "Inspect pool wait time and active connections during peak load.",
            "Review long-running transactions and connection release paths.",
        ),
        (
            "Monitor pool saturation and alert on rising acquisition wait time.",
            "Test pool capacity against peak concurrent demand.",
        ),
    ),
    _RootCausePattern(
        "Database Failure",
        "Database Connection Limit Exhaustion",
        re.compile(r"\btoo many (?:database )?connections\b", re.IGNORECASE),
        "P2 if connection failures or service impact are confirmed.",
        (
            "Inspect database connection counts, configured limits, and client sources.",
            "Review pool settings and limit connection creation across services.",
        ),
        (
            "Alert before database connection limits are reached.",
            "Load-test connection settings across application replicas.",
        ),
    ),
    _RootCausePattern(
        "Database Failure",
        "Database Unavailability",
        re.compile(
            r"\bdatabase (?:server|service) (?:is )?(?:down|unavailable)\b",
            re.IGNORECASE,
        ),
        "P2 if database unavailability is affecting production requests.",
        (
            "Verify database health, network reachability, and dependency status.",
            "Inspect database startup and server logs around the first failure.",
        ),
        (
            "Monitor database readiness and connection success rate.",
            "Test database failover and recovery procedures.",
        ),
    ),
    _RootCausePattern(
        "Storage Failure",
        "Disk Capacity Exhaustion",
        re.compile(
            r"\bno space left on device\b|\bENOSPC\b|"
            r"\b(?:disk|filesystem|file system|volume)(?: capacity)?\s+"
            r"(?:is\s+)?full\b",
            re.IGNORECASE,
        ),
        "P2 if writes or service availability are failing; otherwise reassess from impact.",
        (
            "Identify the affected filesystem and largest files before reclaiming capacity.",
            "Increase affected volume capacity or remove verified disposable files safely.",
        ),
        (
            "Monitor filesystem and volume utilization with early-warning alerts.",
            "Set retention and capacity policies for logs, temporary files, and backups.",
        ),
    ),
    _RootCausePattern(
        "Memory Failure",
        "Memory Exhaustion",
        re.compile(
            r"\bOutOfMemoryError\b|\bOOMKilled\b|\b(?:out of memory|"
            r"memory exhaustion|memory limit exceeded)\b",
            re.IGNORECASE,
        ),
        "P2 if a production workload is terminated or unavailable; confirm scope.",
        (
            "Inspect OOM events and profile memory growth for affected workloads.",
            "Review container memory limits against measured peak working sets.",
        ),
        (
            "Monitor workload memory and alert before configured limits are reached.",
            "Load-test memory use and validate resource requests and limits.",
        ),
    ),
    _RootCausePattern(
        "Network Failure",
        "DNS Resolution Failure",
        re.compile(
            r"\bDNS (?:lookup|resolution) failed\b|"
            r"\btemporary failure in name resolution\b|"
            r"\bcould not resolve (?:host|hostname)\b|\bNXDOMAIN\b",
            re.IGNORECASE,
        ),
        "P2 if production name resolution is blocking requests; confirm scope.",
        (
            "Verify resolver configuration, DNS records, and authoritative responses.",
            "Trace failed lookups from the affected workload and its configured resolver.",
        ),
        (
            "Monitor DNS lookup success and latency for critical service names.",
            "Test DNS resolution from workload networks before deployment.",
        ),
    ),
    _RootCausePattern(
        "Deployment Failure",
        "Container Image Unavailable in Registry",
        re.compile(
            r"\bimage not found in (?:the )?registry\b|"
            r"\bmanifest unknown\b|\bfailed to find image in registry\b",
            re.IGNORECASE,
        ),
        "P2 if a production rollout or recovery is blocked; confirm impact.",
        (
            "Verify the image repository, tag, digest, and registry manifest.",
            "Verify the intended image was published to the configured registry.",
        ),
        (
            "Validate image existence and digest before deployment rollout.",
            "Add a pre-deployment registry pull check for release images.",
        ),
    ),
    _RootCausePattern(
        "Kubernetes Failure",
        "Container Image Retrieval Failure",
        re.compile(
            r"\bImagePullBackOff\b|\bErrImagePull\b|"
            r"\b(?:failed|unable) to pull (?:the )?(?:container )?image\b",
            re.IGNORECASE,
        ),
        "P2 if a production rollout or recovery is blocked; confirm impact.",
        (
            "Inspect registry pull events and verify repository, tag, and credentials.",
            "Verify network reachability and image-pull secret configuration.",
        ),
        (
            "Validate registry credentials and pull access in deployment checks.",
            "Alert on ErrImagePull and ImagePullBackOff before rollout stalls.",
        ),
    ),
    _RootCausePattern(
        "Kubernetes Failure",
        "Container Crash Loop",
        re.compile(r"\bCrashLoopBackOff\b", re.IGNORECASE),
        "P2 if a production workload is unavailable; confirm affected scope.",
        (
            "Inspect previous container logs, exit codes, and termination reasons.",
            "Check startup probes, configuration, dependencies, and resource limits.",
        ),
        (
            "Alert on repeated restarts and CrashLoopBackOff status.",
            "Test deployment smoke checks and validate probe behavior before rollout.",
        ),
    ),
    _RootCausePattern(
        "Security Failure",
        "Access Authorization Failure",
        re.compile(
            r"\bpermission denied\b|\baccess denied\b|\bunauthorized\b|"
            r"\bforbidden\b|\bauthentication failed\b|\binvalid credentials\b",
            re.IGNORECASE,
        ),
        "Classify severity from confirmed access scope, exposure, and service impact.",
        (
            "Verify workload identity permissions and required secret access.",
            "Inspect authentication failures and scope credentials to minimum access.",
        ),
        (
            "Review service-account permissions and secret-access changes.",
            "Monitor and alert on repeated unauthorized or forbidden responses.",
        ),
    ),
)


class RootCauseClassifier:
    """Finds known operational patterns; matches remain root-cause hypotheses."""

    def classify(
        self,
        sources: Sequence[EvidenceReference],
    ) -> tuple[RootCauseCandidate, ...]:
        candidates: list[RootCauseCandidate] = []
        seen: set[str] = set()
        for pattern in _PATTERNS:
            for source in sources:
                match = pattern.expression.search(source.excerpt)
                key = pattern.root_cause
                if match is None or key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    RootCauseCandidate(
                        category=pattern.category,
                        root_cause=pattern.root_cause,
                        supporting_quote=match.group(0),
                        source_id=source.chunk_id,
                        severity_suggestion=pattern.severity_suggestion,
                        recommendation_templates=pattern.recommendation_templates,
                        preventive_action_templates=pattern.preventive_action_templates,
                    )
                )
        return tuple(candidates)
