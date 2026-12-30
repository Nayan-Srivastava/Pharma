from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Request, UploadFile
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates

from app.core.config import Settings
from app.core.security import SESSION_COOKIE_NAME, create_csrf_token, verify_session_token

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def format_ist_date(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    except ValueError:
        return iso_str


def format_ist_short_date(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).strftime("%d %b %Y")
    except ValueError:
        return iso_str


templates.env.filters["ist_datetime"] = format_ist_date
templates.env.filters["ist_date"] = format_ist_short_date


def get_current_admin(request: Request, settings: Settings) -> tuple[str, str] | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return verify_session_token(settings.secret_key, token)


def get_csrf_for_request(request: Request, settings: Settings) -> str:
    session_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    return create_csrf_token(settings.secret_key, session_token)


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def resolve_lang(request: Request, lang_param: Optional[str] = None) -> str:
    active = lang_param if lang_param in ("en", "hi") else request.cookies.get("pharma_lang", "en")
    return active if active in ("en", "hi") else "en"


def apply_lang_cookie(resp: Response, settings: Settings, lang_param: Optional[str]) -> Response:
    if lang_param in ("en", "hi"):
        resp.set_cookie(
            key="pharma_lang",
            value=lang_param,
            max_age=60 * 60 * 24 * 30,
            samesite="lax",
            secure=settings.https_only,
        )
    return resp


async def read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Stream-read an uploaded file up to max_bytes to prevent memory DoS."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"Uploaded file exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).")
        chunks.append(chunk)
    return b"".join(chunks)
