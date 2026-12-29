from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.auth import SESSION_COOKIE_NAME, create_csrf_token, verify_session_token
from app.config import Settings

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
