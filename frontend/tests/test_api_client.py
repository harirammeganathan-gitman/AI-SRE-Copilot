import json

import httpx
import pytest

from frontend.api_client import ApiClient, ApiClientError


def _client(
    handler: httpx.MockTransport,
    *,
    rca_request_timeout_seconds: float = 600,
) -> ApiClient:
    http_client = httpx.Client(base_url="http://api.test", transport=handler)
    return ApiClient(
        "http://api.test",
        rca_request_timeout_seconds=rca_request_timeout_seconds,
        http_client=http_client,
    )


def test_health_returns_unready_dependency_status() -> None:
    client = _client(
        httpx.MockTransport(
            lambda request: httpx.Response(
                503,
                json={"status": "not_ready", "checks": {"postgres": False}},
            )
        )
    )
    try:
        assert client.health() == {"status": "not_ready", "checks": {"postgres": False}}
    finally:
        client.close()


def test_liveness_uses_fastapi_health_endpoint() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"status": "ok"})

    client = _client(httpx.MockTransport(handle))
    try:
        assert client.liveness() == {"status": "ok"}
    finally:
        client.close()

    assert requests[0].url.path == "/health/live"


def test_api_client_sends_bearer_key_to_api_requests() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    http_client = httpx.Client(
        base_url="http://api.test",
        transport=httpx.MockTransport(handle),
    )
    client = ApiClient(
        "http://api.test",
        rca_request_timeout_seconds=600,
        api_key="service-api-key",
        http_client=http_client,
    )
    try:
        client.list_incidents()
    finally:
        client.close()

    assert requests[0].headers["Authorization"] == "Bearer service-api-key"


def test_api_errors_use_backend_message_and_status() -> None:
    client = _client(
        httpx.MockTransport(
            lambda request: httpx.Response(
                422,
                json={"error": {"code": "INVALID_QUERY", "message": "Question is required"}},
            )
        )
    )
    try:
        with pytest.raises(ApiClientError, match="Question is required") as error:
            client.dashboard_summary()
        assert error.value.status_code == 422
    finally:
        client.close()


def test_request_validation_errors_include_field_issues() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(
            422,
            json={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": {
                        "issues": [
                            {
                                "location": ["body", "incident_number"],
                                "message": "String should match pattern",
                                "type": "string_pattern_mismatch",
                            }
                        ]
                    },
                }
            },
        )

    client = _client(
        httpx.MockTransport(handle)
    )
    try:
        with pytest.raises(
            ApiClientError,
            match=r"body\.incident_number: String should match pattern",
        ) as error:
            client.create_incident(
                incident_number="INC-1001",
                title="Database outage",
            )
        assert error.value.status_code == 422
    finally:
        client.close()


def test_api_errors_include_rca_validation_detail() -> None:
    client = _client(
        httpx.MockTransport(
            lambda request: httpx.Response(
                503,
                json={
                    "error": {
                        "code": "SERVICE_UNAVAILABLE",
                        "message": "RCA generation failed",
                        "details": {
                            "validation_error": "evidence must cite a retrieved chunk"
                        },
                    }
                },
            )
        )
    )
    try:
        with pytest.raises(ApiClientError, match="evidence must cite a retrieved chunk"):
            client.generate_rca(incident_id="incident-1", question="Why?")
    finally:
        client.close()


def test_api_errors_include_safe_pydantic_validation_details() -> None:
    client = _client(
        httpx.MockTransport(
            lambda request: httpx.Response(
                503,
                json={
                    "error": {
                        "code": "SERVICE_UNAVAILABLE",
                        "message": "RCA generation failed",
                        "details": {
                            "validation_errors": [
                                {
                                    "location": "severity",
                                    "message": "Input should be P1, P2, P3, P4, or unknown",
                                    "type": "literal_error",
                                }
                            ]
                        },
                    }
                },
            )
        )
    )
    try:
        with pytest.raises(ApiClientError, match="severity: Input should be P1"):
            client.generate_rca(incident_id="incident-1", question="Why?")
    finally:
        client.close()


def test_generation_uses_extended_timeout_and_incident_route() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"root_cause": "test"})

    client = _client(httpx.MockTransport(handle))
    try:
        result = client.generate_rca(
            incident_id="incident-1",
            question="Why did production fail?",
        )
    finally:
        client.close()

    assert result == {"root_cause": "test"}
    assert requests[0].url.path == "/api/v1/incidents/incident-1/rca"
    timeout = requests[0].extensions["timeout"]
    assert timeout["read"] == 600
    assert timeout["connect"] == 5


def test_agentic_investigation_uses_versioned_route_and_extended_timeout() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"agent_trace": ["Supervisor started"]})

    client = _client(httpx.MockTransport(handle))
    try:
        result = client.investigate_agentic(
            incident_id="incident-1",
            question="Why did DNS resolution fail?",
        )
    finally:
        client.close()

    assert result == {"agent_trace": ["Supervisor started"]}
    assert requests[0].method == "POST"
    assert requests[0].url.path == "/api/v1/investigate-agentic"
    assert json.loads(requests[0].content) == {
        "incident_id": "incident-1",
        "question": "Why did DNS resolution fail?",
    }
    timeout = requests[0].extensions["timeout"]
    assert timeout["read"] == 600
    assert timeout["connect"] == 5


def test_github_integration_methods_use_versioned_endpoints() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        client.github_integration_metrics()
        client.github_workflow_runs(limit=10)
        client.github_created_incidents(limit=10)
        client.import_github_workflow(
            {"repository": "acme/payments", "run_id": 7}
        )
        client.investigate_github_run(repository="acme/payments", run_id=7)
    finally:
        client.close()

    assert [request.url.path for request in requests] == [
        "/api/v1/integrations/github/metrics",
        "/api/v1/integrations/github/runs",
        "/api/v1/integrations/github/incidents",
        "/api/v1/integrations/github/import",
        "/api/v1/integrations/github/runs/7/investigate",
    ]
    assert requests[3].method == "POST"
    assert requests[4].url.params["repository"] == "acme/payments"


def test_rca_review_actions_metrics_and_history_use_review_routes() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"ok": True})

    client = _client(httpx.MockTransport(handle))
    try:
        assert client.review_rca(
            report_id="report-1",
            review_status="modified",
            review_notes="Corrected root cause.",
            optional_modified_rca={"root_cause": "New root cause"},
        ) == {"ok": True}
        assert client.get_rca_review_metrics() == {"ok": True}
        assert client.list_rca_review_history("report-1") == {"ok": True}
    finally:
        client.close()

    assert [request.method for request in requests] == ["POST", "GET", "GET"]
    assert [request.url.path for request in requests] == [
        "/api/v1/review-rca",
        "/api/v1/review-rca/metrics",
        "/api/v1/review-rca/history/report-1",
    ]
    assert json.loads(requests[0].content) == {
        "report_id": "report-1",
        "review_status": "modified",
        "review_notes": "Corrected root cause.",
        "optional_modified_rca": {"root_cause": "New root cause"},
    }


def test_rca_timeout_errors_report_the_wait_duration() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    client = _client(
        httpx.MockTransport(handle),
        rca_request_timeout_seconds=690.75,
    )
    try:
        with pytest.raises(ApiClientError, match="Waited 690.75 seconds"):
            client.generate_rca(incident_id="incident-1", question="Why?")
    finally:
        client.close()


def test_incident_creation_and_listing_use_versioned_endpoints() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(201, json={"incident_number": "INC-1001"})
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        created = client.create_incident(
            incident_number="INC-1001",
            title="Database outage",
            severity="P2",
        )
        listed = client.list_incidents()
    finally:
        client.close()

    assert created["incident_number"] == "INC-1001"
    assert listed == {"items": []}
    assert requests[0].url.path == "/api/v1/incidents"
    assert requests[1].url.path == "/api/v1/incidents"


@pytest.mark.parametrize(
    ("incident_number", "title", "expected_issue"),
    [
        (
            "TEST_ET_ETEWQSDFGHGFDSA",
            "Test incident",
            "incident_number: String should match pattern",
        ),
        (
            "INC-1002",
            "x" * 301,
            "title: String should have at most 300 characters",
        ),
    ],
)
def test_incident_creation_validates_request_schema_before_sending(
    incident_number: str,
    title: str,
    expected_issue: str,
) -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(201, json={"incident_number": incident_number})

    client = _client(httpx.MockTransport(handle))
    try:
        with pytest.raises(ApiClientError, match=expected_issue) as error:
            client.create_incident(
                incident_number=incident_number,
                title=title,
            )
        assert error.value.status_code == 422
    finally:
        client.close()

    assert requests == []


def test_upload_and_report_history_are_incident_scoped() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        client.upload_log(
            filename="database.log",
            content=b"connection timeout",
            source_type="application",
            incident_id="incident-uuid",
        )
        client.list_rca_reports(incident_id="incident-uuid")
    finally:
        client.close()

    assert requests[0].url.path == "/api/v1/log-batches"
    assert b"incident-uuid" in requests[0].content
    assert requests[1].url.params["incident_id"] == "incident-uuid"


def test_evaluation_dashboard_uses_versioned_metrics_route() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"benchmark_metrics": {"status": "pending"}})

    client = _client(httpx.MockTransport(handle))
    try:
        result = client.evaluation_dashboard()
    finally:
        client.close()

    assert result == {"benchmark_metrics": {"status": "pending"}}
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/api/v1/dashboard/evaluation"


def test_review_intelligence_and_feedback_dataset_use_versioned_routes() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        client.review_intelligence()
        client.review_feedback_dataset(limit=100, cursor="page-two")
    finally:
        client.close()

    assert requests[0].url.path == "/api/v1/review-rca/intelligence"
    assert requests[1].url.path == "/api/v1/review-rca/dataset"
    assert dict(requests[1].url.params) == {"limit": "100", "cursor": "page-two"}


def test_evaluation_dataset_stats_and_filters_use_versioned_routes() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        client.evaluation_dataset_stats()
        client.evaluation_dataset(
            search="memory",
            approval_status="modified",
            severity="P2",
            category="root_cause",
            sort_by="root_cause",
            sort_order="asc",
            page=2,
            page_size=10,
        )
    finally:
        client.close()

    assert requests[0].url.path == "/api/v1/evaluation/stats"
    assert requests[1].url.path == "/api/v1/evaluation/dataset"
    assert dict(requests[1].url.params) == {
        "search": "memory",
        "approval_status": "modified",
        "severity": "P2",
        "category": "root_cause",
        "sort_by": "root_cause",
        "sort_order": "asc",
        "page": "2",
        "page_size": "10",
    }


def test_ground_truth_metrics_and_comparisons_use_versioned_routes() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": []})

    client = _client(httpx.MockTransport(handle))
    try:
        client.evaluation_metrics()
        client.evaluation_comparison(limit=50, cursor="after-review")
    finally:
        client.close()

    assert requests[0].url.path == "/api/v1/evaluation/metrics"
    assert requests[1].url.path == "/api/v1/evaluation/comparison"
    assert dict(requests[1].url.params) == {
        "limit": "50",
        "cursor": "after-review",
    }


def test_real_incident_corpus_uses_versioned_crud_metrics_and_import_routes() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"items": [], "total": 0})

    client = _client(httpx.MockTransport(handle))
    payload = {"external_id": "INC-1", "title": "DNS"}
    try:
        client.corpus_metrics()
        client.list_corpus(
            search="DNS",
            severity="P1",
            source_name="postmortem",
            linked=False,
            page=2,
            page_size=10,
        )
        client.create_corpus_entry(payload)
        client.update_corpus_entry("corpus-1", payload)
        client.import_corpus([payload])
    finally:
        client.close()

    assert [request.method for request in requests] == [
        "GET",
        "GET",
        "POST",
        "PUT",
        "POST",
    ]
    assert [request.url.path for request in requests] == [
        "/api/v1/corpus/metrics",
        "/api/v1/corpus",
        "/api/v1/corpus",
        "/api/v1/corpus/corpus-1",
        "/api/v1/corpus/import",
    ]
    assert dict(requests[1].url.params) == {
        "search": "DNS",
        "severity": "P1",
        "source_name": "postmortem",
        "linked": "false",
        "page": "2",
        "page_size": "10",
    }
    assert json.loads(requests[-1].content) == {"items": [payload]}
