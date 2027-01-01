"""Stable HTTP errors, request limits, and redacted operational events."""

import json
import logging
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from resolvedesk.cases.demo import StorageUnavailable
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

VERSION = "0.0.0"
MAX_JSON_BYTES = 4096
logger = logging.getLogger("resolvedesk.api")

ERRORS = {
    "invalid_request": (422, "The request does not match the API contract."),
    "session_required": (401, "Start a valid demo session to continue."),
    "csrf_denied": (403, "The write could not be verified."),
    "case_not_found": (404, "Case not found."),
    "idempotency_conflict": (409, "This command key was used with a different request."),
    "invalid_idempotency_key": (
        422,
        "Use an Idempotency-Key of 1 to 128 letters, digits, dashes or underscores.",
    ),
    "route_not_found": (404, "Route not found."),
    "method_not_allowed": (405, "Method not allowed."),
    "request_too_large": (413, "The request body exceeds 4096 bytes."),
    "json_required": (415, "Use application/json for the request body."),
    "storage_unavailable": (503, "Storage is temporarily unavailable."),
    "internal_error": (500, "The request could not be completed."),
}


class ErrorBody(BaseModel):
    """The redacted version-one error contract."""

    code: str
    message: str
    request_id: str


class ApiError(Exception):
    """Signal a known API failure by its stable code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def error_response(
    scope: Scope, code: str, *, headers: dict[str, str] | None = None
) -> JSONResponse:
    """Build an error from fixed messages without request or driver details."""
    status, message = ERRORS[code]
    state = scope["state"]
    state["error_code"] = code
    return JSONResponse(
        ErrorBody(code=code, message=message, request_id=state["request_id"]).model_dump(),
        status_code=status,
        headers=headers,
    )


async def api_error(request: Request, error: ApiError) -> JSONResponse:
    return error_response(request.scope, error.code)


async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    return error_response(request.scope, "invalid_request")


async def storage_unavailable(request: Request, error: StorageUnavailable) -> JSONResponse:
    return error_response(request.scope, "storage_unavailable")


async def framework_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
    code = {
        400: "invalid_request",
        404: "route_not_found",
        405: "method_not_allowed",
        413: "request_too_large",
    }.get(error.status_code, "internal_error")
    allow = (error.headers or {}).get("Allow")
    return error_response(request.scope, code, headers={"Allow": allow} if allow else None)


class HttpBoundary:
    """Guard JSON writes, assign request IDs, and log fixed response metadata."""

    def __init__(self, app: ASGIApp, *, origin: str) -> None:
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        state = scope.setdefault("state", {})
        request_id = uuid4().hex
        state["request_id"] = request_id
        status: int | None = None
        received = 0

        async def bounded_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_JSON_BYTES:
                    raise HTTPException(status_code=413)
            return message

        async def correlated_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            if scope["method"] == "POST":
                headers = Headers(scope=scope)
                media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
                if headers.getlist("origin") != [self.origin]:
                    raise ApiError("csrf_denied")
                if media_type != "application/json":
                    raise ApiError("json_required")
                await self.app(scope, bounded_receive, correlated_send)
            else:
                await self.app(scope, receive, correlated_send)
        except ApiError as error:
            await error_response(scope, error.code)(scope, receive, correlated_send)
        except Exception:
            # Keep untrusted framework and driver exception text out of server logs.
            if status is not None:
                raise
            await error_response(scope, "internal_error")(scope, receive, correlated_send)
        finally:
            if status is not None:
                self.log_response(state, status, started)

    @staticmethod
    def log_response(state: dict, status: int, started: float) -> None:
        """Emit one safe terminal log with no path, body, headers, or exception chain."""
        level = (
            logging.ERROR if status == 500 else logging.WARNING if status == 503 else logging.INFO
        )
        logger.log(
            level,
            json.dumps(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "severity": logging.getLevelName(level),
                    "service": "resolvedesk",
                    "version": VERSION,
                    "event": "http.request.completed",
                    "stage": "api",
                    "request_id": state["request_id"],
                    "status": status,
                    "outcome": "success" if status < 400 else "failed",
                    "error_code": state.get("error_code"),
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                }
            ),
        )
