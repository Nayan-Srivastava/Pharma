from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import Settings, get_settings
from app.core.database import init_db
from app.routes.admin import router as admin_router
from app.routes.public import router as public_router
from app.web import templates

STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger("pharma")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app_settings = settings or get_settings()
    logging.basicConfig(
        level=getattr(logging, app_settings.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(app_settings)
        yield

    app = FastAPI(
        title="Medical Store Stock & Licence Portal",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = app_settings

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self'; "
            "style-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'self'"
        )
        if request.url.path.startswith("/admin"):
            response.headers["Cache-Control"] = "no-store"
            if request.url.path == "/admin/store":
                response.headers["Content-Security-Policy"] = (
                    "default-src 'self'; "
                    "img-src 'self' data: https://*.tile.openstreetmap.org https://unpkg.com; "
                    "style-src 'self' 'unsafe-inline' https://unpkg.com; "
                    "script-src 'self' 'unsafe-inline' https://unpkg.com; "
                    "connect-src 'self' https://nominatim.openstreetmap.org; "
                    "base-uri 'self'; "
                    "form-action 'self'; "
                    "frame-ancestors 'self'"
                )
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code in (301, 302, 303, 307, 308) and exc.headers and "Location" in exc.headers:
            return RedirectResponse(exc.headers["Location"], status_code=exc.status_code)
        titles = {403: "Access Denied", 404: "Page Not Found", 429: "Too Many Requests"}
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "status_code": exc.status_code,
                "title": titles.get(exc.status_code, "Request Error"),
                "message": str(exc.detail or "An error occurred."),
            },
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "status_code": 500,
                "title": "Something Went Wrong",
                "message": "An unexpected error occurred. Please try again in a moment.",
            },
            status_code=500,
        )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(public_router)
    app.include_router(admin_router)
    return app


app = create_app()
