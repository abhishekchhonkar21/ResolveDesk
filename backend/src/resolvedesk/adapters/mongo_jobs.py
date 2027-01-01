"""MongoDB queue claim, migration and publication for case initialisation."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from pymongo import ASCENDING, IndexModel, ReturnDocument, timeout
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import ConnectionFailure, OperationFailure
from resolvedesk.adapters.mongo import JOB_KIND, MAJORITY, case_key, mongo_operation
from resolvedesk.cases.demo import StorageUnavailable
from resolvedesk.worker.jobs import (
    LEASE_DURATION,
    MAX_ATTEMPTS,
    JobLease,
    JobOutcome,
    PublicationRejected,
)

DUE_SORT = [("available_at", ASCENDING), ("_id", ASCENDING)]


class _LeaseExpired(Exception):
    """Abort publication if the deadline passes during the transaction."""


def _lease_filter(lease: JobLease, now: datetime) -> dict[str, Any]:
    return {
        "_id": {**case_key(lease.workspace_id, lease.case_id), "kind": JOB_KIND},
        "status": "leased",
        "lease_token": lease.token,
        "available_at": {"$gt": now},
    }


@dataclass(frozen=True, slots=True)
class MongoJobStore:
    """Use MongoDB as a durable case work queue with fenced publication."""

    database: AsyncDatabase[dict[str, Any]]
    transaction_timeout_seconds: float = 1.5

    async def migrate(self) -> None:
        """Apply the idempotent, additive P1.3 indexes and record schema version 1."""
        with mongo_operation():
            await self.database.jobs.create_indexes(
                [
                    IndexModel(
                        [("_id.kind", ASCENDING), ("status", ASCENDING), *DUE_SORT],
                        name="jobs_due_v1",
                    )
                ]
            )
            await self.database.demo_sessions.create_indexes(
                [IndexModel("workspace_id", name="demo_sessions_workspace_v1", unique=True)]
            )
            await self.database.schema_migrations.update_one(
                {"_id": "durable_commands_v1"}, {"$setOnInsert": {"version": 1}}, upsert=True
            )

    async def claim(self, now: datetime) -> JobLease | None:
        """Reap one expired final attempt and atomically claim the next due job."""
        token = uuid4().hex
        with mongo_operation():
            queue = self.database.jobs.with_options(write_concern=MAJORITY)
            await queue.find_one_and_update(
                {
                    "_id.kind": JOB_KIND,
                    "status": "leased",
                    "available_at": {"$lte": now},
                    "attempts": MAX_ATTEMPTS,
                },
                {
                    "$set": {"status": "failed", "error_code": "lease_exhausted"},
                    "$unset": {"lease_token": ""},
                },
                sort=DUE_SORT,
                hint="jobs_due_v1",
            )
            job = await queue.find_one_and_update(
                {
                    "_id.kind": JOB_KIND,
                    "status": {"$in": ["pending", "leased"]},
                    "available_at": {"$lte": now},
                    "attempts": {"$lt": MAX_ATTEMPTS},
                },
                {
                    "$set": {
                        "status": "leased",
                        "lease_token": token,
                        "available_at": now + LEASE_DURATION,
                    },
                    "$inc": {"attempts": 1},
                    "$unset": {"error_code": ""},
                },
                sort=DUE_SORT,
                hint="jobs_due_v1",
                return_document=ReturnDocument.AFTER,
            )
        if job is None:
            return None
        return JobLease(
            UUID(job["_id"]["workspace_id"]), UUID(job["_id"]["case_id"]), token, job["attempts"]
        )

    async def publish(self, lease: JobLease, clock: Callable[[], datetime]) -> JobOutcome:
        """Fence the lease, recheck workspace and revision, then append one event."""
        scope = case_key(lease.workspace_id, lease.case_id)

        async def finish(session: AsyncClientSession) -> JobOutcome:
            now = clock()
            # Take a write on the leased row first so a competing claim and this
            # transaction cannot both win. Aborting restores the pre-commit lease.
            job = await self.database.jobs.find_one_and_update(
                _lease_filter(lease, now),
                {"$set": {"status": "succeeded"}, "$unset": {"lease_token": ""}},
                session=session,
            )
            if job is None:
                return JobOutcome.LEASE_LOST

            active = await self.database.demo_sessions.find_one(
                {"workspace_id": scope["workspace_id"], "expires_at": {"$gt": now}},
                {"_id": 1},
                session=session,
            )
            case = None
            if active is not None:
                case = await self.database.cases.find_one_and_update(
                    {
                        "_id": scope,
                        "lifecycle": "collecting",
                        "state_version": job["state_version"],
                        "evidence_revision": job["evidence_revision"],
                    },
                    {"$inc": {"state_version": 1}},
                    return_document=ReturnDocument.AFTER,
                    session=session,
                )
            if job["available_at"] <= clock():
                raise _LeaseExpired
            if case is None:
                await self.database.jobs.update_one(
                    {"_id": job["_id"]},
                    {"$set": {"status": "superseded"}},
                    session=session,
                )
                return JobOutcome.SUPERSEDED

            sequence = case["state_version"]
            await self.database.case_events.insert_one(
                {
                    "_id": {**scope, "sequence": sequence},
                    **scope,
                    "sequence": sequence,
                    "kind": "case_initialised",
                    "occurred_at": now,
                    "request_id": job["request_id"],
                },
                session=session,
            )
            return JobOutcome.PUBLISHED

        try:
            with timeout(self.transaction_timeout_seconds):
                async with self.database.client.start_session() as session:
                    return await session.with_transaction(finish, write_concern=MAJORITY)
        except _LeaseExpired:
            return JobOutcome.LEASE_LOST
        except ConnectionFailure as error:
            raise StorageUnavailable from error
        except OperationFailure as error:
            if error.timeout or any(
                error.has_error_label(label)
                for label in ("TransientTransactionError", "UnknownTransactionCommitResult")
            ):
                raise StorageUnavailable from error
            raise PublicationRejected from error

    async def retry(self, lease: JobLease, now: datetime, delay: timedelta) -> JobOutcome:
        """Schedule a transient failure within the attempt cap or mark it terminal."""
        if lease.attempt >= MAX_ATTEMPTS:
            return await self._record_failure(lease, now, "failed", "storage_unavailable", now)
        return await self._record_failure(lease, now, "pending", "storage_unavailable", now + delay)

    async def reject(self, lease: JobLease, now: datetime) -> JobOutcome:
        """Record a permanent failure without spending another attempt."""
        return await self._record_failure(lease, now, "failed", "publication_rejected", now)

    async def _record_failure(
        self, lease: JobLease, now: datetime, status: str, code: str, available_at: datetime
    ) -> JobOutcome:
        with mongo_operation():
            queue = self.database.jobs.with_options(write_concern=MAJORITY)
            result = await queue.update_one(
                _lease_filter(lease, now),
                {
                    "$set": {"status": status, "error_code": code, "available_at": available_at},
                    "$unset": {"lease_token": ""},
                },
            )
        if not result.modified_count:
            return JobOutcome.LEASE_LOST
        return JobOutcome.FAILED if status == "failed" else JobOutcome.RETRY_SCHEDULED
