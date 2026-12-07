import csv
import io
import json
from typing import Any

import pytest

from frontend.pages import evaluation_dataset


class _Column:
    def __init__(self, streamlit: "_FakeStreamlit") -> None:
        self.streamlit = streamlit

    def __enter__(self) -> "_Column":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def metric(self, label: str, value: str) -> None:
        self.streamlit.metrics.append((label, value))

    def download_button(self, label: str, **kwargs: Any) -> None:
        self.streamlit.downloads.append((label, kwargs))


class _FakeStreamlit:
    def __init__(self) -> None:
        self.headings: list[str] = []
        self.metrics: list[tuple[str, str]] = []
        self.downloads: list[tuple[str, dict[str, Any]]] = []
        self.tables: list[list[dict[str, str]]] = []
        self.infos: list[str] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    @staticmethod
    def caption(_: str) -> None:
        return None

    def columns(self, count: int) -> list[_Column]:
        return [_Column(self) for _ in range(count)]

    @staticmethod
    def text_input(_: str) -> str:
        return ""

    @staticmethod
    def selectbox(_: str, options: tuple[str, ...], index: int = 0) -> str:
        return options[index]

    @staticmethod
    def number_input(
        _: str,
        *,
        min_value: int,
        max_value: int,
        value: int,
        step: int,
    ) -> int:
        del min_value, max_value, step
        return value

    def dataframe(self, value: list[dict[str, str]], **_: Any) -> None:
        self.tables.append(value)

    def info(self, value: str) -> None:
        self.infos.append(value)

    def error(self, _: str) -> None:
        raise AssertionError("Unexpected UI error")


def _sample() -> dict[str, Any]:
    return {
        "generated_rca": {"root_cause": "Generated cause"},
        "reviewed_rca": {"root_cause": "Reviewed cause"},
        "approval_status": "modified",
        "reviewed_at": "2026-12-01T00:00:00Z",
    }


def test_evaluation_dataset_page_renders_records_and_all_export_formats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    streamlit = _FakeStreamlit()
    api = type(
        "Api",
        (),
        {
            "evaluation_dataset_stats": lambda self: {
                "total_samples": 1,
                "approved_samples": 0,
                "modified_samples": 1,
                "rejected_samples": 0,
                "approval_rate": 0.0,
                "modification_rate": 1.0,
                "rejection_rate": 0.0,
                "top_corrections": [],
                "most_modified_rca_categories": [],
            },
            "evaluation_dataset": lambda self, **_: {
                "items": [_sample()],
                "total_samples": 1,
                "page": 1,
                "page_size": 25,
            },
        },
    )()
    monkeypatch.setattr(evaluation_dataset, "st", streamlit)
    monkeypatch.setattr(evaluation_dataset, "get_api_client", lambda: api)

    evaluation_dataset.render()

    assert streamlit.headings == [
        "Evaluation Dataset",
        "Dataset Statistics",
        "Dataset Explorer",
        "Export current page",
    ]
    assert ("Total Samples", "1") in streamlit.metrics
    assert streamlit.tables[0][0]["Approval Status"] == "modified"
    assert streamlit.tables[0][0]["Review Timestamp"] == "2026-12-01T00:00:00Z"
    assert [item[0] for item in streamlit.downloads] == [
        "Download JSON",
        "Download JSONL",
        "Download CSV",
    ]
    assert json.loads(streamlit.downloads[0][1]["data"]) == [_sample()]
    assert json.loads(streamlit.downloads[1][1]["data"]) == _sample()
    csv_rows = list(csv.DictReader(io.StringIO(streamlit.downloads[2][1]["data"])))
    assert csv_rows[0]["approval_status"] == "modified"
    assert json.loads(csv_rows[0]["reviewed_rca"]) == {
        "root_cause": "Reviewed cause"
    }


@pytest.mark.parametrize(
    ("file_format", "expected"),
    [
        ("JSON", '[{"root_cause": "Disk exhaustion"}]'),
        ("JSONL", '{"root_cause":"Disk exhaustion"}'),
    ],
)
def test_dataset_export_serializes_supported_formats(
    file_format: str,
    expected: str,
) -> None:
    exported = evaluation_dataset._export_records(
        [{"root_cause": "Disk exhaustion"}],
        file_format,
    )
    if file_format == "JSON":
        assert json.loads(exported) == json.loads(expected)
    else:
        assert exported == expected


def test_dataset_export_rejects_unknown_format() -> None:
    with pytest.raises(ValueError, match="Unsupported dataset export format"):
        evaluation_dataset._export_records([], "XML")
