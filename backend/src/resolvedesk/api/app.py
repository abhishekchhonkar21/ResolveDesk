"""Wire the version-one demo API to its durable MongoDB adapter."""

import re
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from secrets import compare_digest
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Header, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict
from pymongo import AsyncMongoClient
from pymongo.errors import ConfigurationError, InvalidURI
from resolvedesk.adapters.mongo import MongoDemoStore
from resolvedesk.api.http import (
    VERSION,
    ApiError,
    ErrorBody,
    HttpBoundary,
    api_error,
    framework_error,
    invalid_request,
    storage_unavailable,
)
from resolvedesk.api.settings import Settings
from resolvedesk.cases.demo import (
    SESSION_AGE,
    DemoCases,
    IdempotencyConflict,
    Scenario,
    Session,
    StorageUnavailable,
)
from starlette.exceptions import HTTPException as StarletteHTTPException

TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
COMMAND_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
ORIGIN_HEADER = {"name": "Origin", "in": "header", "required": True, "schema": {"type": "string"}}
CSRF_HEADER = {
    "name": "X-CSRF-Token",
    "in": "header",
    "required": True,
    "schema": {"type": "string"},
}
COMMAND_HEADER = {
    "name": "Idempotency-Key",
    "in": "header",
    "required": True,
    "schema": {"type": "string", "minLength": 1, "maxLength": 128},
}


class SessionInput(BaseModel):
    """A new demo session has no client-supplied metadata."""

    model_config = ConfigDict(extra="forbid", strict=True)


class CaseInput(BaseModel):
    """Only a synthetic scenario ID can be selected by an API client."""

    model_config = ConfigDict(extra="forbid")
    scenario_id: Scenario


class SessionView(BaseModel):
    """The session's UTC expiry and per-session request verification token."""

    expires_at: datetime
    csrf_token: str


class CaseView(BaseModel):
    """A case's public fields for its authorised operator."""

    model_config = ConfigDict(from_attributes=True)
    id: UUID
    scenario_id: Scenario
    created_at: datetime
    lifecycle: Literal["collecting"]
    state_version: int
    evidence_revision: int


class Readiness(BaseModel):
    """Readiness of the API and its required storage dependency."""

    status: Literal["ready", "degraded"]
    storage: Literal["ready", "unavailable"]


def get_demo_cases(request: Request) -> DemoCases:
    """Access the use cases wired to this lifespan's connection pool."""
    return request.app.state.demo_cases


Demo = Annotated[DemoCases, Depends(get_demo_cases)]


def register_demo_routes(app: FastAPI, settings: Settings) -> None:
    """Declare the four version-one endpoints with the applicable cookie policy."""
    demo_router = APIRouter(
        prefix="/v1",
        responses={
            422: {"model": ErrorBody},
            500: {"model": ErrorBody},
            503: {"model": ErrorBody},
        },
    )
    cookie_name = "__Host-resolvedesk-demo" if settings.secure_cookie else "resolvedesk-demo"
    session_cookie = APIKeyCookie(name=cookie_name, scheme_name="DemoSession", auto_error=False)

    async def require_session(
        demo: Demo,
        cookie: Annotated[str | None, Security(session_cookie)],
    ) -> Session:
        if cookie is None or TOKEN.fullmatch(cookie) is None:
            raise ApiError("session_required")
        session = await demo.authenticate(cookie)
        if session is None:
            raise ApiError("session_required")
        return session

    CurrentSession = Annotated[Session, Depends(require_session)]

    @demo_router.post(
        "/demo/sessions",
        status_code=201,
        responses={403: {"model": ErrorBody}, 413: {"model": ErrorBody}, 415: {"model": ErrorBody}},
        openapi_extra={"parameters": [ORIGIN_HEADER]},
    )
    async def create_session(payload: SessionInput, response: Response, demo: Demo) -> SessionView:
        token, session = await demo.issue_session()
        response.set_cookie(
            cookie_name,
            token,
            max_age=int(SESSION_AGE.total_seconds()),
            httponly=True,
            secure=settings.secure_cookie,
            samesite="strict",
        )
        return SessionView(expires_at=session.expires_at, csrf_token=session.csrf_token)

    @demo_router.get("/me", responses={401: {"model": ErrorBody}})
    async def current_session(session: CurrentSession) -> SessionView:
        return SessionView(expires_at=session.expires_at, csrf_token=session.csrf_token)

    @demo_router.post(
        "/cases",
        status_code=201,
        responses={status: {"model": ErrorBody} for status in (401, 403, 409, 413, 415)},
        openapi_extra={"parameters": [ORIGIN_HEADER, CSRF_HEADER, COMMAND_HEADER]},
    )
    async def create_case(
        payload: CaseInput,
        request: Request,
        response: Response,
        demo: Demo,
        session: CurrentSession,
        csrf_token: Annotated[
            str | None, Header(alias="X-CSRF-Token", include_in_schema=False)
        ] = None,
    ) -> CaseView:
        if (
            csrf_token is None
            or TOKEN.fullmatch(csrf_token) is None
            or not compare_digest(csrf_token, session.csrf_token)
        ):
            raise ApiError("csrf_denied")
        keys = request.headers.getlist("Idempotency-Key")
        if len(keys) != 1 or COMMAND_KEY.fullmatch(keys[0]) is None:
            raise ApiError("invalid_idempotency_key")
        try:
            case = await demo.create_case(
                session, payload.scenario_id, keys[0], request.state.request_id
            )
        except IdempotencyConflict as conflict:
            raise ApiError("idempotency_conflict") from conflict
        response.headers["Location"] = f"/v1/cases/{case.id}"
        return CaseView.model_validate(case)

    @demo_router.get(
        "/cases/{case_id}", responses={401: {"model": ErrorBody}, 404: {"model": ErrorBody}}
    )
    async def read_case(
        case_id: UUID,
        demo: Demo,
        session: CurrentSession,
    ) -> CaseView:
        case = await demo.read_case(session, case_id)
        if case is None:
            raise ApiError("case_not_found")
        return CaseView.model_validate(case)

    app.include_router(demo_router)


def create_app(
    settings: Settings | None = None,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> FastAPI:
    """Create the API and open its bounded MongoDB connection during lifespan."""
    settings = settings if settings is not None else Settings.from_environment()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        try:
            client = AsyncMongoClient(
                settings.mongo_uri.get_secret_value(),
                connect=False,
                tz_aware=True,
                timeoutMS=settings.mongo_timeout_ms,
                serverSelectionTimeoutMS=settings.mongo_timeout_ms,
            )
        except (ConfigurationError, InvalidURI, ValueError):
            raise RuntimeError("Invalid ResolveDesk MongoDB connection settings") from None
        async with client:
            store = MongoDemoStore(
                client[settings.mongo_database], settings.mongo_timeout_ms / 1000
            )
            app.state.demo_cases = DemoCases(store, clock)
            yield

    app = FastAPI(
        title="ResolveDesk",
        version=VERSION,
        lifespan=lifespan,
        redirect_slashes=False,
    )
    app.add_middleware(HttpBoundary, origin=settings.origin)
    app.add_exception_handler(ApiError, api_error)
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(StorageUnavailable, storage_unavailable)
    app.add_exception_handler(StarletteHTTPException, framework_error)

    @app.get("/health/live")
    async def liveness() -> dict[str, Literal["live"]]:
        return {"status": "live"}

    @app.get("/health/ready", responses={503: {"model": Readiness}})
    async def readiness(request: Request, response: Response, demo: Demo) -> Readiness:
        try:
            if await demo.store.ready():
                return Readiness(status="ready", storage="ready")
        except StorageUnavailable:
            pass
        request.state.error_code = "storage_unavailable"
        response.status_code = 503
        return Readiness(status="degraded", storage="unavailable")

    register_demo_routes(app, settings)
    return app
