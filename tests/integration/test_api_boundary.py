"""Verify the HTTP boundary and real MongoDB workspace isolation."""

import json
import logging
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from socket import socket
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pymongo import MongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import OperationFailure
from resolvedesk.api.app import create_app
from resolvedesk.api.settings import Settings

ORIGIN = "https://resolvedesk.test"
MONGO_URI = "mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true"
COOKIE = "__Host-resolvedesk-demo"


@dataclass
class Clock:
    now: datetime

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture(scope="module", autouse=True)
def mongo_service() -> None:
    compose_file = Path(__file__).resolve().parents[2] / "compose.yaml"
    subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            "resolvedesk-p1-1",
            "-f",
            str(compose_file),
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "90",
            "mongo",
        ],
        check=True,
        timeout=120,
    )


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
def browser(settings: Settings, clock: Clock) -> Iterator[TestClient]:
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


def create_case(client: TestClient, csrf_token: str) -> Response:
    return client.post(
        "/v1/cases",
        json={"scenario_id": "grn"},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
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
        headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf, "X-Request-ID": sentinel}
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
