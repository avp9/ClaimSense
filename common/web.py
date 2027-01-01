"""App skeleton: request IDs, one error format and a health check."""
import asyncio
import hmac
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .auth import ApiError, audit
from .service_keys import HEADER, UNKNOWN_CALLER

OPEN_PATHS = {"/health", "/docs", "/openapi.json"}
REQUEST_ID = "X-Request-ID"
log = logging.getLogger("claimsense")


def log_event(event: str, level: int = logging.INFO, **fields) -> None:
    """One JSON object per line, ready for a log collector. Never pass claim or personal data."""
    log.log(level, json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                               "event": event, **fields}))


def _log_to_stderr() -> None:
    if not log.handlers:
        log.addHandler(logging.StreamHandler())
        log.setLevel(logging.INFO)


def _incoming_id(request: Request) -> str:
    """Keep the ID the gateway started with. Callers without a service key cannot choose one."""
    with suppress(ValueError):
        if request.state.caller:
            return str(uuid.UUID(request.headers.get(REQUEST_ID, "")))
    return str(uuid.uuid4())


def error_response(request: Request, status: int, code: str, message: str,
                   retryable: bool = False) -> JSONResponse:
    return JSONResponse(status_code=status, content={
        "code": code, "message": message,
        "request_id": request.state.request_id, "retryable": retryable,
    })


def _caller(request: Request, service_keys: dict[str, str]) -> str | None:
    supplied = request.headers.get(HEADER, "").encode()
    for name, key in service_keys.items():
        if hmac.compare_digest(supplied, key.encode()):
            return name
    return None


def base_app(title: str, service_keys: dict[str, str] | None = None) -> FastAPI:
    """service_keys: callers allowed in, by name. None only for the public gateway."""
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        _log_to_stderr()  # only when served, so tests stay quiet
        task = asyncio.create_task(app.state.background()) if app.state.background else None
        yield
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title=title, version="1.0.0", lifespan=lifespan)
    app.state.background = None  # a coroutine to run while the app is up
    app.state.on_request = None  # called with (method, route, status, duration_ms)

    def record(request: Request, status: int, started: float) -> None:
        if request.url.path == "/health":
            return
        route = getattr(request.scope.get("route"), "path", "unmatched")  # no IDs from the URL
        duration = round((time.perf_counter() - started) * 1000)
        log_event("request", service=title, request_id=request.state.request_id,
                  caller=request.state.caller, method=request.method, route=route,
                  status=status, duration_ms=duration)
        if app.state.on_request:
            try:
                app.state.on_request(request.method, route, status, duration)
            except Exception as error:  # monitoring must never break a request
                log_event("metric_failed", logging.ERROR, error=type(error).__name__)

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        started = time.perf_counter()
        request.state.caller = None
        if service_keys is not None and request.url.path not in OPEN_PATHS:
            request.state.caller = _caller(request, service_keys)
        request.state.request_id = _incoming_id(request)
        if (service_keys is not None and request.url.path not in OPEN_PATHS
                and request.state.caller is None):
            audit(request, "anonymous", "none", UNKNOWN_CALLER)
            response = error_response(request, 403, UNKNOWN_CALLER,
                                      "Direct access is not allowed. Use the gateway.")
        else:
            try:
                response = await call_next(request)
            except Exception:
                record(request, 500, started)
                raise
        record(request, response.status_code, started)
        response.headers[REQUEST_ID] = request.state.request_id
        return response

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return error_response(request, exc.status, exc.code, exc.message, exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        # Name the bad fields without echoing the submitted values back.
        where = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
        return error_response(request, 422, "validation_error", f"Invalid request: {where}")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app
