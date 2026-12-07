from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

MIGRATION_DIRECTORY = Path(__file__).resolve().parents[1] / "database" / "postgres" / "migrations"
MIGRATION_LOCK_ID = 8_431_092_761
MIGRATION_FILENAME = re.compile(r"(?P<number>\d{3})_[a-z0-9][a-z0-9_]*\.sql")
logger = logging.getLogger(__name__)


def discover_migrations(directory: Path = MIGRATION_DIRECTORY) -> tuple[Path, ...]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Migration directory does not exist: {directory}")

    migrations = tuple(sorted(directory.glob("*.sql")))
    if not migrations:
        raise RuntimeError(f"No SQL migrations found in {directory}")

    numbers: list[int] = []
    for migration in migrations:
        match = MIGRATION_FILENAME.fullmatch(migration.name)
        if match is None:
            raise RuntimeError(f"Invalid migration filename: {migration.name}")
        numbers.append(int(match.group("number")))

    if numbers != list(range(1, len(migrations) + 1)):
        raise RuntimeError(
            "Migration files must be numbered contiguously from 001; "
            f"found: {', '.join(migration.name for migration in migrations)}"
        )

    return migrations


async def run_migrations(
    database_url: str,
    migration_directory: Path = MIGRATION_DIRECTORY,
) -> tuple[str, ...]:
    if not database_url.strip():
        raise ValueError("AI_SRE_DATABASE_URL must not be empty")

    migrations = discover_migrations(migration_directory)
    migration_ids = {migration.name for migration in migrations}
    connection = await asyncpg.connect(dsn=database_url, timeout=30)
    lock_acquired = False

    try:
        await connection.fetchval("SELECT pg_advisory_lock($1)", MIGRATION_LOCK_ID)
        lock_acquired = True
        await connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                migration_id TEXT PRIMARY KEY,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        records = await connection.fetch("SELECT migration_id, checksum FROM schema_migrations")
        applied = {str(record["migration_id"]): str(record["checksum"]) for record in records}

        unknown_migrations = set(applied) - migration_ids
        if unknown_migrations:
            names = ", ".join(sorted(unknown_migrations))
            raise RuntimeError(f"Database contains migrations missing from this checkout: {names}")

        newly_applied: list[str] = []
        for migration in migrations:
            migration_id = migration.name
            sql = migration.read_text(encoding="utf-8")
            if not sql.strip():
                raise RuntimeError(f"Migration is empty: {migration_id}")

            checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
            stored_checksum = applied.get(migration_id)
            if stored_checksum is not None:
                if stored_checksum != checksum:
                    raise RuntimeError(f"Applied migration was modified: {migration_id}")
                logger.info("Skipping applied migration %s", migration_id)
                continue

            logger.info("Applying migration %s", migration_id)
            async with connection.transaction():
                await connection.execute(sql)
                await connection.execute(
                    """
                    INSERT INTO schema_migrations (migration_id, checksum)
                    VALUES ($1, $2)
                    """,
                    migration_id,
                    checksum,
                )
            newly_applied.append(migration_id)

        return tuple(newly_applied)
    finally:
        try:
            if lock_acquired:
                await connection.fetchval("SELECT pg_advisory_unlock($1)", MIGRATION_LOCK_ID)
        finally:
            await connection.close()


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    database_url = os.environ.get("AI_SRE_DATABASE_URL", "").strip()
    if not database_url:
        raise SystemExit("AI_SRE_DATABASE_URL is required to run migrations")

    applied = asyncio.run(run_migrations(database_url))
    if applied:
        logger.info("Applied %d migration(s)", len(applied))
    else:
        logger.info("Database schema is already up to date")


if __name__ == "__main__":
    main()
