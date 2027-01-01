"""MongoDB storage for demo sessions, scoped cases and their commands."""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from pymongo import timeout
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import ConnectionFailure, DuplicateKeyError, OperationFailure
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern
from resolvedesk.cases.demo import Case, IdempotencyConflict, Scenario, Session, StorageUnavailable

JOB_KIND = "initialise_case"
MAJORITY = WriteConcern(w="majority")


class _ReceiptExists(Exception):
    """Distinguish a duplicate receipt from another failed write."""


def case_key(workspace_id: UUID, case_id: UUID) -> dict[str, str]:
    """Make the ordered BSON key for the authoritative case."""
    return {"workspace_id": str(workspace_id), "case_id": str(case_id)}


def _case_from_record(case_id: UUID, record: dict[str, Any]) -> Case:
    return Case(
        id=case_id,
        scenario_id=Scenario(record["scenario_id"]),
        created_at=record["created_at"],
        lifecycle=record["lifecycle"],
        state_version=record["state_version"],
        evidence_revision=record["evidence_revision"],
    )


@contextmanager
def mongo_operation() -> Generator[None]:
    """Translate driver failures before they reach the HTTP boundary."""
    try:
        yield
    except (ConnectionFailure, OperationFailure) as error:
        raise StorageUnavailable from error


@dataclass(frozen=True, slots=True)
class MongoDemoStore:
    """Use MongoDB's unique _id index for session and scoped case lookup."""

    database: AsyncDatabase[dict[str, Any]]
    transaction_timeout_seconds: float = 1.5

    async def ready(self) -> bool:
        """Check for a writable primary and read access to the application collections."""
        with mongo_operation():
            result = await self.database.command("hello")
            if result.get("isWritablePrimary") is not True:
                return False
            # An impossible key checks access without loading a session or case.
            await self.database.demo_sessions.find_one({"_id": ""}, {"_id": 1})
            await self.database.cases.find_one({"_id": ""}, {"_id": 1})
            return True

    async def insert_session(self, digest: str, session: Session) -> None:
        """Store the hash of the cookie and the server-side session record."""
        with mongo_operation():
            await self.database.demo_sessions.insert_one(
                {
                    "_id": digest,
                    "workspace_id": str(session.workspace_id),
                    "csrf_token": session.csrf_token,
                    "expires_at": session.expires_at,
                }
            )

    async def find_session(self, digest: str, now: datetime) -> Session | None:
        """Load an unexpired session by the cookie digest."""
        with mongo_operation():
            record = await self.database.demo_sessions.find_one(
                {"_id": digest, "expires_at": {"$gt": now}},
            )
        if record is None:
            return None
        return Session(UUID(record["workspace_id"]), record["csrf_token"], record["expires_at"])

    async def create_case(
        self, workspace_id: UUID, case: Case, key_digest: str, request_id: str
    ) -> Case:
        """Commit case, event, receipt and work together, or replay a matching receipt."""
        scope = case_key(workspace_id, case.id)
        receipt_key = {
            "workspace_id": str(workspace_id),
            "command": "create_case",
            "key_digest": key_digest,
        }
        # The validated scenario is the complete version-one command body.
        body_digest = sha256(case.scenario_id.value.encode("ascii")).hexdigest()
        case_fields = {
            "scenario_id": case.scenario_id.value,
            "created_at": case.created_at,
            "lifecycle": case.lifecycle,
            "state_version": case.state_version,
            "evidence_revision": case.evidence_revision,
        }

        async def write_command(session: AsyncClientSession) -> None:
            try:
                await self.database.command_receipts.insert_one(
                    {
                        "_id": receipt_key,
                        "body_digest": body_digest,
                        "case_id": str(case.id),
                        "result": case_fields,
                    },
                    session=session,
                )
            except DuplicateKeyError:
                raise _ReceiptExists from None
            await self.database.cases.insert_one({"_id": scope, **case_fields}, session=session)
            await self.database.case_events.insert_one(
                {
                    "_id": {**scope, "sequence": 1},
                    **scope,
                    "sequence": 1,
                    "kind": "case_created",
                    "occurred_at": case.created_at,
                    "request_id": request_id,
                },
                session=session,
            )
            await self.database.jobs.insert_one(
                {
                    "_id": {**scope, "kind": JOB_KIND},
                    "status": "pending",
                    "available_at": case.created_at,
                    "attempts": 0,
                    "state_version": case.state_version,
                    "evidence_revision": case.evidence_revision,
                    "request_id": request_id,
                },
                session=session,
            )

        with mongo_operation(), timeout(self.transaction_timeout_seconds):
            try:
                async with self.database.client.start_session() as session:
                    await session.with_transaction(write_command, write_concern=MAJORITY)
            except _ReceiptExists:
                receipts = self.database.command_receipts.with_options(
                    read_concern=ReadConcern("majority")
                )
                receipt = await receipts.find_one({"_id": receipt_key})
                if receipt is None:
                    raise StorageUnavailable
                if receipt["body_digest"] != body_digest:
                    raise IdempotencyConflict
                return _case_from_record(UUID(receipt["case_id"]), receipt["result"])
        return case

    async def find_case(self, workspace_id: UUID, case_id: UUID) -> Case | None:
        """Find one case using the exact same compound key used by insertion."""
        with mongo_operation():
            record = await self.database.cases.find_one(
                {"_id": case_key(workspace_id, case_id)},
            )
        if record is None:
            return None
        return _case_from_record(case_id, record)
