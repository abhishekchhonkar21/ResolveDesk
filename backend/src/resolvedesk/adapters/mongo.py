"""MongoDB storage for the first API boundary."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import ConnectionFailure, OperationFailure
from resolvedesk.cases.demo import Case, Scenario, Session, StorageUnavailable


@contextmanager
def mongo_operation() -> Iterator[None]:
    """Translate driver failures before they reach the HTTP boundary."""
    try:
        yield
    except (ConnectionFailure, OperationFailure) as error:
        raise StorageUnavailable from error


@dataclass(frozen=True, slots=True)
class MongoDemoStore:
    """Use MongoDB's unique _id index for session and scoped case lookup."""

    database: AsyncDatabase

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

    async def insert_case(self, workspace_id: UUID, case: Case) -> None:
        """Insert the case with the server-owned scope as part of its key."""
        with mongo_operation():
            await self.database.cases.insert_one(
                {
                    "_id": {"workspace_id": str(workspace_id), "case_id": str(case.id)},
                    "scenario_id": case.scenario_id.value,
                    "created_at": case.created_at,
                    "lifecycle": case.lifecycle,
                    "state_version": case.state_version,
                    "evidence_revision": case.evidence_revision,
                }
            )

    async def find_case(self, workspace_id: UUID, case_id: UUID) -> Case | None:
        """Find one case using the exact same compound key used by insertion."""
        with mongo_operation():
            record = await self.database.cases.find_one(
                {"_id": {"workspace_id": str(workspace_id), "case_id": str(case_id)}},
            )
        if record is None:
            return None
        return Case(
            id=case_id,
            scenario_id=Scenario(record["scenario_id"]),
            created_at=record["created_at"],
            lifecycle=record["lifecycle"],
            state_version=record["state_version"],
            evidence_revision=record["evidence_revision"],
        )
