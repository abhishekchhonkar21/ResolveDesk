"""Local commands to migrate the queue or run one worker step."""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from time import perf_counter

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError
from resolvedesk.adapters.mongo_jobs import MongoJobStore
from resolvedesk.api.settings import Settings
from resolvedesk.cases.demo import StorageUnavailable
from resolvedesk.worker.jobs import run_once


async def execute(command: str, settings: Settings) -> str:
    """Use one bounded MongoDB connection pool for a local worker invocation."""
    async with AsyncMongoClient(
        settings.mongo_uri.get_secret_value(),
        tz_aware=True,
        timeoutMS=settings.mongo_timeout_ms,
        serverSelectionTimeoutMS=settings.mongo_timeout_ms,
    ) as client:
        store = MongoJobStore(client[settings.mongo_database], settings.mongo_timeout_ms / 1000)
        if command == "migrate":
            await store.migrate()
            return "migrated"
        return await run_once(store)


def main() -> int:
    """Report a safe structured outcome without exposing connection details."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["migrate", "run-once"])
    started = perf_counter()
    command = parser.parse_args().command
    try:
        outcome = asyncio.run(execute(command, Settings.from_environment()))
        error_code = "attempts_exhausted" if outcome == "failed" else None
    except (PyMongoError, StorageUnavailable, ValueError):
        outcome, error_code = "failed", "worker_unavailable"
    print(
        json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "severity": "ERROR" if error_code else "INFO",
                "event": f"worker.{command}",
                "stage": "worker",
                "outcome": outcome,
                "error_code": error_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            }
        )
    )
    return int(error_code is not None)


if __name__ == "__main__":
    raise SystemExit(main())
