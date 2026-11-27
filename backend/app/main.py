"""FastAPI application entry point."""

from __future__ import annotations

import logging
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.container import Container
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.routers import artifacts, auth, findings, health, reports, runs, stats, testcases
from config.settings import Settings, get_settings

log = logging.getLogger("app")


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "details": details}}, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        log.warning("%s: %s", exc.code, exc.message)
        return _error(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError):
        # Only location and message: never echo submitted values back (they may be secrets).
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return _error(422, "validation_failed", "The request is not valid.", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        return _error(exc.status_code, "http_error", str(exc.detail))


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        container = Container(settings)
        app.state.container = container
        if stale := container.repository.fail_interrupted_runs():
            log.warning("Marked %d interrupted run(s) as failed", stale)
        log.info("Backend ready. Engine=%s model=%s", settings.effective_llm_mode,
                 settings.model_chain[:1] if settings.effective_llm_mode == "live" else "-")
        if problem := container.browser_factory.check():
            log.error("Browser setup problem: %s", problem)
        if settings.effective_llm_mode == "simulated":
            log.warning("No AI model configured: personas are SIMULATED by rules")
        if container.auth.setup_required:
            log.warning("No user account exists yet. Run ./create-admin.sh to create the administrator.")
        if not settings.browser_sandbox:
            log.warning("Browser sandbox is OFF: only test websites you trust")
        yield
        await container.run_service.shutdown()
        log.info("Backend stopped")

    app = FastAPI(title="Persona UX Testing Agent", version="1.0.0", lifespan=lifespan)
    register_error_handlers(app)

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        request_id = secrets.token_hex(4)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("Unhandled error [%s] %s %s", request_id, request.method, request.url.path)
            response = _error(500, "internal_error", f"Internal error. Reference: {request_id}")
        response.headers["X-Request-ID"] = request_id
        # Path only (no query string). Routine polling is logged at DEBUG.
        path = request.url.path
        quiet = request.method == "GET" and (path.startswith(("/api/artifacts", "/demo-shop"))
                                             or path.endswith(("/events", "/health")) or path.count("/") == 3)
        log.log(logging.DEBUG if quiet and response.status_code < 400 else logging.INFO, "[%s] %s %s -> %d (%.0f ms)",
                request_id, request.method, path, response.status_code, (time.perf_counter() - started) * 1000)
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.host_allowlist)
    # Added last so it is the outermost layer and error responses also get CORS headers.
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins,
        allow_origin_regex=settings.allowed_origin_regex or None,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "Authorization"],
        expose_headers=["Content-Disposition"], allow_private_network=True)

    for module in (auth, health, stats, runs, testcases, findings, artifacts, reports):
        app.include_router(module.router)
    if settings.demo_shop_dir.is_dir():
        app.mount("/demo-shop", StaticFiles(directory=settings.demo_shop_dir, html=True), name="demo-shop")
    return app


app = create_app()
