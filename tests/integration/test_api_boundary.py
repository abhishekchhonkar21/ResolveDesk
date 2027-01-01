"""Verify the HTTP boundary and real MongoDB workspace isolation."""

import asyncio
import json
import logging
import os
import select
import subprocess
import sys
from collections.abc import Generator, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from socket import socket
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pymongo import AsyncMongoClient, MongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import OperationFailure
from resolvedesk.adapters.mongo_jobs import MongoJobStore
from resolvedesk.api.app import create_app
from resolvedesk.api.settings import Settings
from resolvedesk.worker.jobs import LEASE_DURATION, JobLease, JobOutcome, run_once

ORIGIN = "https://resolvedesk.test"
MONGO_URI = "mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true"
COOKIE = "__Host-resolvedesk-demo"
ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ["docker", "compose", "-p", "resolvedesk-p1-1", "-f", str(ROOT / "compose.yaml")]
UP = [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "90"]


@dataclass
class Clock:
    now: datetime

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture(scope="module", autouse=True)
def mongo_service() -> None:
    subprocess.run([*UP, "mongo"], check=True, timeout=120)


@pytest.fixture
def settings() -> Iterator[Settings]:
    database = f"p1_2_{uuid4().hex}"
    yield Settings(
        origin=ORIGIN, mongo_uri=MONGO_URI, mongo_database=database, mongo_timeout_ms=600
    )
    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        mongo.drop_database(database)


@pytest.fixture
def clock() -> Clock:
    return Clock(datetime(2027, 1, 1, 0, 0, tzinfo=UTC))


@contextmanager
def browser(settings: Settings, clock: Clock) -> Generator[TestClient]:
    with TestClient(create_app(settings, clock=clock), base_url=settings.origin) as client:
        yield client


def create_session(client: TestClient) -> str:
    response = client.post("/v1/demo/sessions", json={}, headers={"Origin": ORIGIN})
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    cookie = response.headers["Set-Cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=strict" in cookie
    assert "Path=/" in cookie and "Domain=" not in cookie and "Max-Age=86400" in cookie
    assert client.cookies[COOKIE] not in response.text
    return response.json()["csrf_token"]


def create_case(
    client: TestClient, csrf_token: str, key: str | None = None, scenario: str = "grn"
) -> Response:
    return client.post(
        "/v1/cases",
        json={"scenario_id": scenario},
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": csrf_token,
            "Idempotency-Key": key or uuid4().hex,
        },
    )


def assert_error(response: Response, status: int, code: str) -> None:
    assert response.status_code == status
    payload = response.json()
    assert payload["code"] == code
    assert payload["request_id"] == response.headers["X-Request-ID"]
    UUID(payload["request_id"])
    assert response.headers["Cache-Control"] == "no-store"


def test_workspace_owns_reads_across_api_restarts(settings: Settings, clock: Clock) -> None:
    clock.now += timedelta(microseconds=123456)
    with browser(settings, clock) as first:
        csrf = create_session(first)
        result = create_case(first, csrf)
        assert result.status_code == 201
        created = result.json()
        assert created["scenario_id"] == "grn"
        assert created["lifecycle"] == "collecting"
        assert created["state_version"] == 1
        assert created["evidence_revision"] == 0
        UUID(created["id"])
        with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
            stored = mongo[settings.mongo_database].cases.find_one()
            assert stored is not None
            assert stored["lifecycle"] == "collecting"
            assert stored["state_version"] == 1
            assert stored["evidence_revision"] == 0
        path = f"/v1/cases/{created['id']}"
        assert result.headers["Location"] == path
        assert first.get(path).json() == created
        owner_cookie = first.cookies[COOKIE]

    with browser(settings, clock) as first, browser(settings, clock) as second:
        first.cookies.set(COOKIE, owner_cookie)
        assert first.get("/v1/me").json()["csrf_token"] == csrf
        assert first.get(path).json() == created
        assert_error(second.get(path), 401, "session_required")
        second.cookies.set(COOKIE, "A" * 43, domain="resolvedesk.test", path="/")
        assert_error(second.get(path), 401, "session_required")
        second.cookies.clear()
        second_csrf = create_session(second)
        rejected = second.get(path)
        assert_error(rejected, 404, "case_not_found")
        missing = second.get(f"/v1/cases/{uuid4()}")
        assert_error(missing, 404, "case_not_found")
        assert rejected.json()["message"] == missing.json()["message"]
        assert created["id"] not in rejected.text
        own = create_case(second, second_csrf)
        assert own.status_code == 201
        assert second.get(own.headers["Location"]).json() == own.json()
        assert_error(first.get(own.headers["Location"]), 404, "case_not_found")


def test_session_expires_exactly_at_24_hours(settings: Settings, clock: Clock) -> None:
    with browser(settings, clock) as client:
        csrf = create_session(client)
        result = create_case(client, csrf)
        assert result.status_code == 201
        clock.now += timedelta(hours=24) - timedelta(milliseconds=1)
        assert client.get(result.headers["Location"]).status_code == 200
        clock.now += timedelta(milliseconds=1)
        assert_error(client.get(result.headers["Location"]), 401, "session_required")
        assert_error(client.get("/v1/me"), 401, "session_required")
        assert_error(create_case(client, csrf), 401, "session_required")


def test_case_csrf_and_origin_are_required(settings: Settings, clock: Clock) -> None:
    with browser(settings, clock) as first, browser(settings, clock) as second:
        csrf = create_session(first)
        foreign_csrf = create_session(second)
        for headers in (
            {"X-CSRF-Token": csrf},
            {"Origin": "https://sub.resolvedesk.test", "X-CSRF-Token": csrf},
            {"Origin": ORIGIN},
            {"Origin": ORIGIN, "X-CSRF-Token": foreign_csrf},
        ):
            response = first.post("/v1/cases", json={"scenario_id": "grn"}, headers=headers)
            assert_error(response, 403, "csrf_denied")

        for origin in (None, "https://other.test"):
            headers = {} if origin is None else {"Origin": origin}
            response = first.post("/v1/demo/sessions", json={}, headers=headers)
            assert_error(response, 403, "csrf_denied")
            assert "Set-Cookie" not in response.headers

    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        assert mongo[settings.mongo_database].cases.count_documents({}) == 0
        assert mongo[settings.mongo_database].demo_sessions.count_documents({}) == 2


def test_rejects_forged_scope_and_redacts_logs(
    settings: Settings, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="resolvedesk.api")
    sentinel = "synthetic-sensitive-value-for-redaction"
    with browser(settings, clock) as client:
        csrf = create_session(client)
        cookie = client.cookies[COOKIE]
        headers = {
            "Origin": ORIGIN,
            "X-CSRF-Token": csrf,
            "X-Request-ID": sentinel,
            "Idempotency-Key": uuid4().hex,
        }
        for body in (
            {"scenario_id": "grn", "tenant_id": sentinel},
            {"scenario_id": "grn", "workspace_id": sentinel},
            {"scenario_id": sentinel},
            {"scenario_id": 123},
        ):
            response = client.post(f"/v1/cases?debug={sentinel}", json=body, headers=headers)
            assert_error(response, 422, "invalid_request")
            assert sentinel not in response.text
        response = client.post(
            "/v1/demo/sessions", json={"workspace_id": sentinel}, headers={"Origin": ORIGIN}
        )
        assert_error(response, 422, "invalid_request")

    for value in (sentinel, csrf, cookie):
        assert value not in caplog.text
    events = [
        json.loads(record.message) for record in caplog.records if record.name == "resolvedesk.api"
    ]
    assert any(
        event["request_id"] == response.headers["X-Request-ID"]
        and event["error_code"] == "invalid_request"
        for event in events
    )
    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        database = mongo[settings.mongo_database]
        assert database.cases.count_documents({}) == 0
        session = database.demo_sessions.find_one()
        assert session is not None
        assert cookie not in str(session)
        assert database.demo_sessions.count_documents({}) == 1


def test_write_body_limit_and_json_content_type(settings: Settings, clock: Clock) -> None:
    with browser(settings, clock) as client:
        headers = {"Origin": ORIGIN}
        assert_error(
            client.post("/v1/demo/sessions", data={}, headers=headers), 415, "json_required"
        )
        oversized = client.post(
            "/v1/demo/sessions",
            content=iter([b" " * 3000, b" " * 3000]),
            headers={**headers, "Content-Type": "application/json"},
        )
        assert_error(oversized, 413, "request_too_large")
        broken = client.post(
            "/v1/demo/sessions",
            content=b"{",
            headers={**headers, "Content-Type": "application/json"},
        )
        assert_error(broken, 422, "invalid_request")


def test_health_stays_live_when_storage_is_unavailable(
    settings: Settings, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    with browser(settings, clock) as client:
        assert client.get("/health/live").json() == {"status": "live"}
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "storage": "ready"}

    caplog.set_level(logging.INFO, logger="resolvedesk.api")
    with socket() as unavailable:
        unavailable.bind(("127.0.0.1", 0))
        port = unavailable.getsockname()[1]
        broken = Settings(
            origin=ORIGIN,
            mongo_uri=f"mongodb://127.0.0.1:{port}/",
            mongo_database=settings.mongo_database,
            mongo_timeout_ms=150,
        )
        with browser(broken, clock) as client:
            assert client.get("/health/live").json() == {"status": "live"}
            ready = client.get("/health/ready")
            assert ready.status_code == 503
            assert ready.json() == {"status": "degraded", "storage": "unavailable"}
            assert ready.headers["X-Request-ID"]
            denied = client.post("/v1/demo/sessions", json={}, headers={"Origin": ORIGIN})
            assert_error(denied, 503, "storage_unavailable")
            assert str(port) not in denied.text
    assert "Connection refused" not in caplog.text


def test_unexpected_store_data_returns_a_redacted_error(
    settings: Settings, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    sentinel = "synthetic-corrupt-scenario-value"
    with browser(settings, clock) as client:
        csrf = create_session(client)
        result = create_case(client, csrf)
        assert result.status_code == 201
        with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
            updated = mongo[settings.mongo_database].cases.update_one(
                {}, {"$set": {"scenario_id": sentinel}}
            )
            assert updated.modified_count == 1
        denied = client.get(result.headers["Location"])
        assert_error(denied, 500, "internal_error")

    assert sentinel not in denied.text
    assert sentinel not in caplog.text


def test_readiness_is_degraded_when_storage_access_is_denied(
    settings: Settings, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def denied_read(*args, **kwargs) -> None:
        raise OperationFailure("synthetic role cannot read the database", code=13)

    monkeypatch.setattr(AsyncCollection, "find_one", denied_read)
    with browser(settings, clock) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "degraded", "storage": "unavailable"}


def test_openapi_describes_the_write_guards(settings: Settings) -> None:
    paths = create_app(settings).openapi()["paths"]
    start = paths["/v1/demo/sessions"]["post"]
    create = paths["/v1/cases"]["post"]
    for endpoint in (start, create):
        assert any(
            parameter["name"].lower() == "origin" and parameter["required"]
            for parameter in endpoint["parameters"]
        )
    assert any(
        parameter["name"].lower() == "x-csrf-token" and parameter["required"]
        for parameter in create["parameters"]
    )
    assert create["security"] == [{"DemoSession": []}]


@pytest.mark.parametrize(
    "origin",
    [
        "http://resolvedesk.test",
        "https://resolvedesk.test/path",
        "*",
        "https://*",
        "https://resolvedesk.test:",
        "https://resolvedesk.test\\attacker.test",
    ],
)
def test_configuration_rejects_unsafe_origins(origin: str) -> None:
    with pytest.raises(ValueError):
        Settings(origin=origin)


def test_configuration_matches_the_serialized_browser_origin() -> None:
    assert Settings(origin="https://ResolveDesk.TEST:443").origin == ORIGIN
    assert Settings(origin="http://[0:0:0:0:0:0:0:1]:8000").origin == "http://[::1]:8000"


def test_case_creation_replays_one_atomic_command(settings: Settings, clock: Clock) -> None:
    with browser(settings, clock) as first, browser(settings, clock) as other:
        csrf = create_session(first)
        key = uuid4().hex
        with ThreadPoolExecutor(max_workers=6) as callers:
            results = list(callers.map(lambda _: create_case(first, csrf, key), range(6)))

        assert [response.status_code for response in results] == [201] * 6
        assert len({response.headers["Location"] for response in results}) == 1
        assert all(response.json() == results[0].json() for response in results)
        assert_error(
            create_case(first, csrf, key, "offsetting-prices"), 409, "idempotency_conflict"
        )
        case_path = results[0].headers["Location"]
        other_case = create_case(other, create_session(other), key)
        assert other_case.status_code == 201
        assert other_case.headers["Location"] != case_path
        assert_error(other.get(case_path), 404, "case_not_found")

    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        database = mongo[settings.mongo_database]
        assert database.cases.count_documents({}) == 2
        assert database.command_receipts.count_documents({}) == 2
        assert database.case_events.count_documents({"kind": "case_created", "sequence": 1}) == 2
        assert database.jobs.count_documents({"status": "pending"}) == 2
        assert key not in str(list(database.command_receipts.find()))


def test_failed_event_write_rolls_back_entire_case_command(
    settings: Settings, clock: Clock
) -> None:
    with browser(settings, clock) as client, MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        csrf = create_session(client)
        database = mongo[settings.mongo_database]
        # Force a real duplicate-key failure on the event write inside the transaction.
        database.case_events.create_index("kind", unique=True)
        database.case_events.insert_one({"kind": "case_created", "fixture": True})
        key = uuid4().hex
        assert_error(create_case(client, csrf, key), 503, "storage_unavailable")
        assert database.cases.count_documents({}) == 0
        assert database.command_receipts.count_documents({}) == 0
        assert database.case_events.count_documents({}) == 1
        assert database.jobs.count_documents({}) == 0

        database.case_events.delete_one({"fixture": True})
        assert create_case(client, csrf, key).status_code == 201


def test_missing_idempotency_key_cannot_create_a_case(settings: Settings, clock: Clock) -> None:
    with browser(settings, clock) as client:
        csrf = create_session(client)
        response = client.post(
            "/v1/cases",
            json={"scenario_id": "grn"},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
        assert_error(response, 422, "invalid_idempotency_key")

    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        assert mongo[settings.mongo_database].cases.count_documents({}) == 0


def test_crashed_runner_is_reclaimed_and_cannot_publish(
    settings: Settings, clock: Clock, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    subprocess.run(UP, check=True, timeout=120)
    caplog.set_level(logging.INFO, logger="resolvedesk.api")
    with browser(settings, clock) as client, browser(settings, clock) as foreign:
        csrf = create_session(client)
        key = uuid4().hex
        created = create_case(client, csrf, key)
        assert created.status_code == 201
        case_id = UUID(created.json()["id"])

        async def migrate() -> None:
            async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
                await MongoJobStore(mongo[settings.mongo_database]).migrate()

        asyncio.run(migrate())
        # This separate process uses the real claim path and is killed before finishing.
        lease_file = tmp_path / "lease.json"
        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                """
import asyncio, json, sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from pymongo import AsyncMongoClient
from resolvedesk.adapters.mongo_jobs import MongoJobStore

async def main():
    async with AsyncMongoClient(sys.argv[1], tz_aware=True, timeoutMS=5000) as mongo:
        lease = await MongoJobStore(mongo[sys.argv[2]]).claim(datetime.fromisoformat(sys.argv[3]))
        assert lease is not None
        Path(sys.argv[4]).write_text(json.dumps(asdict(lease), default=str))
        print("claimed", flush=True)
        await asyncio.Event().wait()

asyncio.run(main())
""",
                MONGO_URI,
                settings.mongo_database,
                clock.now.isoformat(),
                str(lease_file),
            ],
            env={
                **os.environ,
                "PYTHONPATH": str(ROOT / "backend/src"),
            },
            stdout=subprocess.PIPE,
        )
        try:
            assert process.stdout is not None
            assert select.select([process.stdout], [], [], 10)[0]
            assert process.stdout.readline() == b"claimed\n"
        finally:
            process.kill()
            process.communicate(timeout=10)
        assert process.returncode < 0
        old = json.loads(lease_file.read_text())
        assert UUID(old["case_id"]) == case_id
        other = create_case(foreign, create_session(foreign))
        assert other.status_code == 201

        async def initialise_other_case() -> None:
            async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
                store = MongoJobStore(mongo[settings.mongo_database])
                lease = await store.claim(clock.now)
                assert lease is not None and str(lease.case_id) == other.json()["id"]
                assert await store.publish(lease, clock) == JobOutcome.PUBLISHED

        asyncio.run(initialise_other_case())
        subprocess.run([*COMPOSE, "restart"], check=True, timeout=45)
        subprocess.run(UP, check=True, timeout=120)

        async def recover() -> None:
            async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
                store = MongoJobStore(mongo[settings.mongo_database])
                assert (
                    await store.claim(clock.now + LEASE_DURATION - timedelta(milliseconds=1))
                    is None
                )
                expired_at = clock.now + LEASE_DURATION
                first = JobLease(UUID(old["workspace_id"]), case_id, old["token"], old["attempt"])
                assert await store.publish(first, Clock(expired_at)) == JobOutcome.LEASE_LOST
                second = await store.claim(expired_at)
                assert second is not None and second.case_id == case_id and second.attempt == 2
                assert await store.publish(first, Clock(expired_at)) == JobOutcome.LEASE_LOST
                assert await store.publish(second, Clock(expired_at)) == JobOutcome.PUBLISHED
                assert await store.publish(second, Clock(expired_at)) == JobOutcome.LEASE_LOST

        asyncio.run(recover())
        assert create_case(client, csrf, key).json() == created.json()
        assert client.get(created.headers["Location"]).json()["state_version"] == 2
        assert foreign.get(other.headers["Location"]).json()["state_version"] == 2
        assert_error(foreign.get(created.headers["Location"]), 404, "case_not_found")
        assert_error(client.get(other.headers["Location"]), 404, "case_not_found")

    with MongoClient(MONGO_URI, timeoutMS=5_000) as mongo:
        database = mongo[settings.mongo_database]
        events = list(database.case_events.find({"case_id": str(case_id)}).sort("sequence"))
        assert [event["kind"] for event in events] == ["case_created", "case_initialised"]
        assert {event["request_id"] for event in events} == {created.headers["X-Request-ID"]}
        assert database.jobs.count_documents({"status": "succeeded", "attempts": 2}) == 1
    assert any(
        json.loads(record.message)["request_id"] == created.headers["X-Request-ID"]
        for record in caplog.records
        if record.name == "resolvedesk.api"
    )


def test_job_retries_due_work_and_stops_after_three_attempts(
    settings: Settings, clock: Clock
) -> None:
    with browser(settings, clock) as client:
        assert create_case(client, create_session(client)).status_code == 201

    async def retry_work() -> None:
        async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
            database = mongo[settings.mongo_database]
            store = MongoJobStore(database)
            await store.migrate()
            await store.migrate()
            assert "jobs_due_v1" in await database.jobs.index_information()
            assert "demo_sessions_workspace_v1" in await database.demo_sessions.index_information()
            assert await database.schema_migrations.count_documents({"version": 1}) == 1
            now = clock.now
            for attempt, delay in [(1, timedelta(seconds=1)), (2, timedelta(seconds=2))]:
                lease = await store.claim(now)
                assert lease is not None and lease.attempt == attempt
                assert await store.retry(lease, now, delay) == JobOutcome.RETRY_SCHEDULED
                assert await store.claim(now + delay - timedelta(milliseconds=1)) is None
                now += delay
            last = await store.claim(now)
            assert last is not None and last.attempt == 3
            assert await store.claim(now + LEASE_DURATION) is None
            assert (
                await database.jobs.count_documents(
                    {"status": "failed", "attempts": 3, "error_code": "lease_exhausted"}
                )
                == 1
            )
            assert await store.publish(last, Clock(now + LEASE_DURATION)) == JobOutcome.LEASE_LOST
            assert await database.case_events.count_documents({}) == 1

    asyncio.run(retry_work())


@pytest.mark.parametrize("invalidated", ["evidence", "session"])
def test_publish_rechecks_evidence_and_workspace(
    settings: Settings, clock: Clock, invalidated: str
) -> None:
    with browser(settings, clock) as client:
        assert create_case(client, create_session(client)).status_code == 201

    async def publish_after_change() -> None:
        async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
            database = mongo[settings.mongo_database]
            store = MongoJobStore(database)
            await store.migrate()
            lease = await store.claim(clock.now)
            assert lease is not None
            if invalidated == "evidence":
                await database.cases.update_one({}, {"$inc": {"evidence_revision": 1}})
            else:
                await database.demo_sessions.update_one({}, {"$set": {"expires_at": clock.now}})
            assert await store.publish(lease, clock) == JobOutcome.SUPERSEDED
            assert await database.case_events.count_documents({}) == 1
            assert await database.jobs.count_documents({"status": "superseded"}) == 1

    asyncio.run(publish_after_change())


def test_worker_stops_after_a_permanent_publication_failure(
    settings: Settings, clock: Clock
) -> None:
    with browser(settings, clock) as client:
        assert create_case(client, create_session(client)).status_code == 201

    async def run_failed_job() -> None:
        async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
            database = mongo[settings.mongo_database]
            store = MongoJobStore(database)
            await store.migrate()
            event = await database.case_events.find_one({"kind": "case_created"})
            assert event is not None
            scope = {"workspace_id": event["workspace_id"], "case_id": event["case_id"]}
            await database.case_events.insert_one({"_id": {**scope, "sequence": 2}})
            assert await run_once(store, clock=clock) == JobOutcome.FAILED
            assert (
                await database.jobs.count_documents(
                    {"status": "failed", "attempts": 1, "error_code": "publication_rejected"}
                )
                == 1
            )
            assert await database.cases.count_documents({"state_version": 1}) == 1
            assert await database.case_events.count_documents({"kind": "case_initialised"}) == 0

    asyncio.run(run_failed_job())


def test_publication_aborts_if_lease_expires_during_transaction(
    settings: Settings, clock: Clock
) -> None:
    with browser(settings, clock) as client:
        assert create_case(client, create_session(client)).status_code == 201

    async def race_deadline() -> None:
        async with AsyncMongoClient(MONGO_URI, tz_aware=True, timeoutMS=5_000) as mongo:
            database = mongo[settings.mongo_database]
            store = MongoJobStore(database)
            await store.migrate()
            lease = await store.claim(clock.now)
            assert lease is not None
            moments = iter(
                [
                    clock.now + LEASE_DURATION - timedelta(milliseconds=1),
                    clock.now + LEASE_DURATION,
                ]
            )
            assert await store.publish(lease, lambda: next(moments)) == JobOutcome.LEASE_LOST
            assert await database.cases.count_documents({"state_version": 1}) == 1
            assert await database.case_events.count_documents({}) == 1
            assert await store.claim(clock.now + LEASE_DURATION) is not None

    asyncio.run(race_deadline())
