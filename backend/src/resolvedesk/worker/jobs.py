"""Bounded retry policy and entry point for one durable worker step."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from random import random
from typing import Protocol
from uuid import UUID

from resolvedesk.cases.demo import StorageUnavailable

LEASE_DURATION = timedelta(seconds=30)
MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class JobLease:
    """A worker's authority to attempt one job under the supplied token."""

    workspace_id: UUID
    case_id: UUID
    token: str
    attempt: int


class JobOutcome(StrEnum):
    """Terminal results of one worker step."""

    IDLE = "idle"
    PUBLISHED = "published"
    LEASE_LOST = "lease_lost"
    SUPERSEDED = "superseded"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"


class PublicationRejected(Exception):
    """A permanent storage rejection prevented publication."""


class JobStore(Protocol):
    """Atomically claim, publish, or record a temporary failure."""

    async def claim(self, now: datetime) -> JobLease | None: ...
    async def publish(self, lease: JobLease, clock: Callable[[], datetime]) -> JobOutcome: ...
    async def retry(self, lease: JobLease, now: datetime, delay: timedelta) -> JobOutcome: ...
    async def reject(self, lease: JobLease, now: datetime) -> JobOutcome: ...


def retry_delay(attempt: int, jitter: float) -> timedelta:
    """Back off 1, 2 or 4 seconds after failures, plus up to 250 ms of jitter."""
    if not 1 <= attempt <= MAX_ATTEMPTS or not 0 <= jitter <= 1:
        raise ValueError("Invalid attempt or jitter")
    return timedelta(seconds=2 ** (attempt - 1) + 0.25 * jitter)


async def run_once(
    store: JobStore,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    jitter: Callable[[], float] = random,
) -> JobOutcome:
    """Claim one job and finish or defer it. Crashes leave the lease recoverable."""
    lease = await store.claim(clock())
    if lease is None:
        return JobOutcome.IDLE
    try:
        return await store.publish(lease, clock)
    except StorageUnavailable:
        return await store.retry(lease, clock(), retry_delay(lease.attempt, jitter()))
    except PublicationRejected:
        return await store.reject(lease, clock())
