"""App skeleton: request IDs, one error format and a health check."""
import hmac
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .auth import ApiError, audit
from .service_keys import HEADER, UNKNOWN_CALLER

OPEN_PATHS = {"/health", "/docs", "/openapi.json"}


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
    app = FastAPI(title=title, version="1.0.0")

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        request.state.caller = None
        if service_keys is not None and request.url.path not in OPEN_PATHS:
            request.state.caller = _caller(request, service_keys)
        if (service_keys is not None and request.url.path not in OPEN_PATHS
                and request.state.caller is None):
            audit(request, "anonymous", "none", UNKNOWN_CALLER)
            response = error_response(request, 403, UNKNOWN_CALLER,
                                      "Direct access is not allowed. Use the gateway.")
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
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
