"""FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from backend.api import exports, invoices
from backend.api.schemas import InvoiceOut
from backend.config import get_settings
from backend.db.session import build_engine, database_is_up
from backend.extraction.providers import build_providers
from backend.logs import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = build_engine(settings)
        app.state.providers = build_providers(settings)
        yield
        app.state.engine.dispose()

    app = FastAPI(title="GST Invoice Agent", lifespan=lifespan)
    app.state.settings = settings
    limiter = Limiter(key_func=get_remote_address)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.middleware("http")
    async def reject_huge_requests(request: Request, call_next):
        # Stop oversized bodies before they are read. The exact file limit is checked later.
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > settings.max_upload_bytes + 64 * 1024:
            return JSONResponse({"detail": "Request is too large."}, status_code=413)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health(request: Request) -> JSONResponse:
        if database_is_up(request.app.state.engine):
            return JSONResponse({"status": "ok", "database": "up"})
        return JSONResponse({"status": "error", "database": "down"}, status_code=503)

    router = invoices.router
    for path, endpoint in (
        ("/invoices", invoices.upload_invoice),
        ("/invoices/email", invoices.upload_email_invoice),
    ):
        app.add_api_route(
            path,
            limiter.limit(settings.upload_rate_limit)(endpoint),
            methods=["POST"],
            response_model=InvoiceOut,
            dependencies=router.dependencies,
        )
    app.include_router(router)
    app.include_router(exports.router)
    return app
