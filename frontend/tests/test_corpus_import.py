import json

import pytest

from frontend.corpus_import import parse_corpus_import


def test_parse_json_incident_corpus_records() -> None:
    record = {
        "external_id": "INC-1",
        "title": "DNS incident",
        "expected_root_cause": "Resolver failure",
        "expected_severity": "P1",
        "expected_impact": "Requests failed",
    }

    parsed = parse_corpus_import(
        json.dumps([record]).encode(),
        "incidents.json",
    )

    assert parsed == [
        {
            **record,
            "source_name": "manual",
            "description": "",
            "expected_consequences": [],
        }
    ]


def test_parse_jsonl_and_csv_corpus_records() -> None:
    jsonl = (
        '{"external_id":"INC-1","title":"First","expected_root_cause":"DNS",'
        '"expected_severity":"P1","expected_impact":"Requests failed"}\n'
    )
    csv_data = (
        "external_id,source_name,title,expected_root_cause,expected_severity,"
        "expected_impact,expected_consequences\n"
        'INC-2,postmortem,"Disk incident",Disk full,P2,Writes failed,'
        '"Write errors;Queueing"\n'
    )

    jsonl_result = parse_corpus_import(jsonl.encode(), "incidents.jsonl")
    csv_result = parse_corpus_import(csv_data.encode(), "incidents.csv")

    assert jsonl_result[0]["external_id"] == "INC-1"
    assert csv_result[0]["expected_consequences"] == ["Write errors", "Queueing"]
    assert csv_result[0]["source_name"] == "postmortem"


@pytest.mark.parametrize(
    ("content", "filename", "message"),
    [
        (b"{bad}", "incidents.json", "Invalid JSON"),
        (b"{bad}", "incidents.jsonl", "Invalid JSONL"),
        (b"external_id,title\nINC-1,Incident", "incidents.csv", "missing required"),
        (b"[]", "incidents.xlsx", "Choose a"),
    ],
)
def test_invalid_corpus_import_is_rejected(
    content: bytes,
    filename: str,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        parse_corpus_import(content, filename)


def test_corpus_import_rejects_files_over_ten_mib() -> None:
    with pytest.raises(ValueError, match="10 MiB"):
        parse_corpus_import(b" " * (10 * 1024 * 1024 + 1), "incidents.json")
