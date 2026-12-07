from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import asyncpg
import pytest

from scripts import run_migrations as migration_runner


class FakeDatabase:
    def __init__(self) -> None:
        self.applied: dict[str, str] = {}
        self.migration_sql: list[str] = []
        self.committed_transactions = 0
        self.closed_connections = 0


class FakeTransaction:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool:
        if exception_type is None:
            self.connection.database.committed_transactions += 1
        return False


class FakeConnection:
    def __init__(self, database: FakeDatabase) -> None:
        self.database = database

    async def fetchval(self, query: str, *args: object) -> None:
        return None

    async def execute(self, query: str, *args: object) -> str:
        if query.lstrip().startswith("CREATE TABLE IF NOT EXISTS schema_migrations"):
            return "CREATE TABLE"
        if query.lstrip().startswith("INSERT INTO schema_migrations"):
            self.database.applied[str(args[0])] = str(args[1])
        else:
            self.database.migration_sql.append(query)
        return "OK"

    async def fetch(self, query: str) -> list[dict[str, str]]:
        return [
            {"migration_id": migration_id, "checksum": checksum}
            for migration_id, checksum in self.database.applied.items()
        ]

    def transaction(self) -> FakeTransaction:
        return FakeTransaction(self)

    async def close(self) -> None:
        self.database.closed_connections += 1


def test_repository_migrations_include_001_through_010() -> None:
    migrations = migration_runner.discover_migrations()
    numbers = [migration.name[:3] for migration in migrations]

    assert numbers[:10] == [f"{number:03d}" for number in range(1, 11)]


def test_discover_migrations_rejects_numbering_gaps(tmp_path: Path) -> None:
    (tmp_path / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "003_third.sql").write_text("SELECT 3;", encoding="utf-8")

    with pytest.raises(RuntimeError, match="numbered contiguously"):
        migration_runner.discover_migrations(tmp_path)


def test_runner_applies_each_migration_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "002_second.sql").write_text("SELECT 2;", encoding="utf-8")
    database = FakeDatabase()

    async def fake_connect(*, dsn: str, timeout: float) -> Any:
        assert dsn == "postgresql://test"
        assert timeout == 30
        return FakeConnection(database)

    monkeypatch.setattr(asyncpg, "connect", fake_connect)

    first_run = asyncio.run(migration_runner.run_migrations("postgresql://test", tmp_path))
    second_run = asyncio.run(migration_runner.run_migrations("postgresql://test", tmp_path))

    assert first_run == ("001_first.sql", "002_second.sql")
    assert second_run == ()
    assert len(database.migration_sql) == 2
    assert database.committed_transactions == 2
    assert database.closed_connections == 2


def test_runner_rejects_modified_applied_migration(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    database = FakeDatabase()
    database.applied["001_first.sql"] = "0" * 64

    async def fake_connect(*, dsn: str, timeout: float) -> Any:
        return FakeConnection(database)

    monkeypatch.setattr(asyncpg, "connect", fake_connect)

    with pytest.raises(RuntimeError, match="Applied migration was modified"):
        asyncio.run(migration_runner.run_migrations("postgresql://test", tmp_path))

    assert database.closed_connections == 1
