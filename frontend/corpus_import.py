import csv
import io
import json
from pathlib import PurePath
from typing import Any

_MAX_IMPORT_ITEMS = 500
_MAX_IMPORT_BYTES = 10 * 1024 * 1024
_OPTIONAL_FIELDS = ("occurred_at", "service_name", "source_url", "report_id")


def parse_corpus_import(content: bytes, filename: str) -> list[dict[str, Any]]:
    if len(content) > _MAX_IMPORT_BYTES:
        raise ValueError("Import files must not exceed 10 MiB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Import files must use UTF-8 encoding.") from exc

    suffix = PurePath(filename).suffix.casefold()
    if suffix == ".json":
        payload = _parse_json(text)
        if not isinstance(payload, list):
            raise ValueError("JSON imports must contain an array of incident objects.")
        records = payload
    elif suffix in {".jsonl", ".ndjson"}:
        records = _parse_jsonl(text)
    elif suffix == ".csv":
        records = _parse_csv(text)
    else:
        raise ValueError("Choose a .json, .jsonl, .ndjson, or .csv file.")

    if not records:
        raise ValueError("The import file does not contain any incidents.")
    if len(records) > _MAX_IMPORT_ITEMS:
        raise ValueError(f"Import at most {_MAX_IMPORT_ITEMS} incidents at a time.")
    if not all(isinstance(record, dict) for record in records):
        raise ValueError("Every imported incident must be a JSON object or CSV row.")
    return [_normalize_record(record) for record in records]


def _parse_json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON at line {exc.lineno}: {exc.msg}") from exc


def _parse_jsonl(text: str) -> list[Any]:
    records: list[Any] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at line {line_number}: {exc.msg}") from exc
    return records


def _parse_csv(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV imports must include a header row.")
    headers = [header.strip() for header in reader.fieldnames]
    required = {
        "external_id",
        "title",
        "expected_root_cause",
        "expected_severity",
        "expected_impact",
    }
    if missing := required.difference(headers):
        raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}.")
    records: list[dict[str, Any]] = []
    for row in reader:
        item = {
            key.strip(): value
            for key, value in row.items()
            if key is not None
        }
        raw_consequences = (item.get("expected_consequences") or "").strip()
        if raw_consequences:
            if raw_consequences.startswith("["):
                consequences = _parse_json(raw_consequences)
                if not isinstance(consequences, list):
                    raise ValueError("CSV expected_consequences must be a JSON array.")
                item["expected_consequences"] = consequences
            else:
                item["expected_consequences"] = [
                    value.strip()
                    for value in raw_consequences.split(";")
                    if value.strip()
                ]
        records.append(item)
    return records


def _normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(record)
    for field in _OPTIONAL_FIELDS:
        if normalized.get(field) == "":
            normalized[field] = None
    normalized.setdefault("source_name", "manual")
    normalized.setdefault("description", "")
    normalized.setdefault("expected_consequences", [])
    consequences = normalized["expected_consequences"]
    if isinstance(consequences, str):
        normalized["expected_consequences"] = [
            item.strip() for item in consequences.split(";") if item.strip()
        ]
    return normalized
