from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from app.core.security import SlidingWindowRateLimiter
from app.services.i18n_service import get_translations
from app.services.stock_service import get_last_upload, get_upload_history, search_medicines
from app.services.store_service import get_store_info
from app.web import apply_lang_cookie, get_client_ip, resolve_lang, templates

router = APIRouter()
public_search_limiter = SlidingWindowRateLimiter(max_attempts=120, window_seconds=60)


@router.get("/", response_class=HTMLResponse)
def public_home(
    request: Request,
    q: str = Query(default="", max_length=120),
    status: str = Query(default="all"),
    page: int = Query(default=1, ge=1),
    lang: Optional[str] = Query(default=None),
):
    """Render the public pharmacy disclosure and searchable stock page."""
    if not public_search_limiter.allow(get_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a moment and try again.")

    settings = request.app.state.settings
    if status not in ("all", "in", "out"):
        status = "all"

    active_lang = resolve_lang(request, lang)

    store = get_store_info(settings.db_path)
    last_upload = get_last_upload(settings.db_path)
    medicines, total, page, total_pages = search_medicines(
        settings.db_path,
        query=q,
        status_filter=status,
        page=page,
        per_page=settings.items_per_page,
    )

    resp = templates.TemplateResponse(
        request,
        "public/index.html",
        {
            "store": store,
            "last_upload": last_upload,
            "medicines": medicines,
            "total": total,
            "q": q,
            "status": status,
            "page": page,
            "total_pages": total_pages,
            "lang": active_lang,
            "t": get_translations(active_lang),
        },
    )
    return apply_lang_cookie(resp, settings, lang)


@router.get("/history", response_class=HTMLResponse)
def public_history(request: Request, lang: Optional[str] = Query(default=None)):
    """Render the public weekly stock upload history page."""
    if not public_search_limiter.allow(get_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a moment and try again.")

    settings = request.app.state.settings
    active_lang = resolve_lang(request, lang)
    store = get_store_info(settings.db_path)
    uploads = get_upload_history(settings.db_path, limit=12)

    resp = templates.TemplateResponse(
        request,
        "public/history.html",
        {
            "store": store,
            "uploads": uploads,
            "lang": active_lang,
            "t": get_translations(active_lang),
        },
    )
    return apply_lang_cookie(resp, settings, lang)


@router.get("/media/{filename}")
def serve_media(request: Request, filename: str):
    """Safely serve uploaded pharmacist media files."""
    settings = request.app.state.settings
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name:
        raise HTTPException(status_code=404, detail="Not found")
    file_path = (settings.media_dir / safe_name).resolve()
    if not str(file_path).startswith(str(settings.media_dir.resolve())) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(
        file_path,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/health")
def health_check():
    return JSONResponse({"status": "ok"})
