"""Session and case rules for the disposable synthetic demo."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from hashlib import sha256
from secrets import token_urlsafe
from typing import Literal, Protocol
from uuid import UUID, uuid4

SESSION_AGE = timedelta(hours=24)


class Scenario(StrEnum):
    """Server-owned demo choices. Evidence is added through later intake."""

    GRN = "grn"
    OFFSETTING_PRICES = "offsetting-prices"
    UNCLEAR_REJECTION = "unclear-rejection"


@dataclass(frozen=True, slots=True)
class Session:
    """The verified workspace and expiry for one demo browser session."""

    workspace_id: UUID
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class Case:
    """The initial record for a synthetic case before evidence is added."""

    id: UUID
    scenario_id: Scenario
    created_at: datetime
    lifecycle: Literal["collecting"] = "collecting"
    state_version: int = 1
    evidence_revision: int = 0


class StorageUnavailable(Exception):
    """The durable store could not complete an operation."""


class IdempotencyConflict(Exception):
    """A command key already belongs to a different request in this workspace."""


class DemoStore(Protocol):
    """Persist demo records and read cases within a required workspace."""

    async def ready(self) -> bool: ...
    async def insert_session(self, digest: str, session: Session) -> None: ...
    async def find_session(self, digest: str, now: datetime) -> Session | None: ...
    async def create_case(
        self, workspace_id: UUID, case: Case, key_digest: str, request_id: str
    ) -> Case: ...
    async def find_case(self, workspace_id: UUID, case_id: UUID) -> Case | None: ...


@dataclass(frozen=True, slots=True)
class DemoCases:
    """Issue disposable workspace credentials and manage scoped case shells."""

    store: DemoStore
    clock: Callable[[], datetime]

    def _record_time(self) -> datetime:
        # Use the timestamp precision stored by BSON so creation and reads agree.
        now = self.clock()
        return now.replace(microsecond=now.microsecond // 1000 * 1000)

    async def issue_session(self) -> tuple[str, Session]:
        """Create an independent workspace and an opaque bearer cookie value."""
        token = token_urlsafe(32)
        session = Session(uuid4(), token_urlsafe(32), self._record_time() + SESSION_AGE)
        await self.store.insert_session(sha256(token.encode("ascii")).hexdigest(), session)
        return token, session

    async def authenticate(self, token: str) -> Session | None:
        """Resolve a validated cookie value to a workspace before its expiry."""
        digest = sha256(token.encode("ascii")).hexdigest()
        session = await self.store.find_session(digest, self.clock())
        if session is not None and session.expires_at > self.clock():
            return session
        return None

    async def create_case(
        self, session: Session, scenario: Scenario, key: str, request_id: str
    ) -> Case:
        """Record the case command, or replay its original result in this workspace."""
        case = Case(uuid4(), scenario, self._record_time())
        key_digest = sha256(key.encode("ascii")).hexdigest()
        return await self.store.create_case(session.workspace_id, case, key_digest, request_id)

    async def read_case(self, session: Session, case_id: UUID) -> Case | None:
        """Look up a case by the verified workspace and the requested ID."""
        return await self.store.find_case(session.workspace_id, case_id)
