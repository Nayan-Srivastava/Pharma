from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from app.i18n import get_translations
from app.repository import get_last_upload, get_store_info, search_medicines
from app.web import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def public_home(
    request: Request,
    q: str = Query(default="", max_length=120),
    status: str = Query(default="all"),
    page: int = Query(default=1, ge=1),
    lang: Optional[str] = Query(default=None),
):
    settings = request.app.state.settings
    if status not in ("all", "in", "out"):
        status = "all"

    active_lang = lang if lang in ("en", "hi") else request.cookies.get("pharma_lang", "en")
    if active_lang not in ("en", "hi"):
        active_lang = "en"

    store = get_store_info(settings.db_path)
    last_upload = get_last_upload(settings.db_path)
    medicines, total = search_medicines(
        settings.db_path,
        query=q,
        status_filter=status,
        page=page,
        per_page=settings.items_per_page,
    )
    total_pages = max(1, math.ceil(total / settings.items_per_page))
    if page > total_pages:
        page = total_pages
        medicines, total = search_medicines(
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
    if lang in ("en", "hi"):
        resp.set_cookie(
            key="pharma_lang",
            value=active_lang,
            max_age=60 * 60 * 24 * 30,
            samesite="lax",
            secure=settings.https_only,
        )
    return resp


@router.get("/media/{filename}")
def serve_media(request: Request, filename: str):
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
