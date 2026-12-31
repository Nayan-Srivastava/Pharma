from __future__ import annotations

import json
import secrets
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.core.security import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    SlidingWindowRateLimiter,
    create_csrf_token,
    create_session_token,
    hash_password,
    password_version,
    verify_csrf_token,
    verify_password,
)
from app.services.i18n_service import get_translations, transliterate_to_hindi
from app.services.qr_service import generate_qr_png, generate_qr_svg
from app.services.stock_service import (
    StockImportError,
    build_sanitized_preview,
    delete_preview,
    get_column_mapping,
    get_last_upload,
    get_preview,
    get_stock_age_days,
    get_stock_counts,
    is_sensitive_header,
    parse_spreadsheet_bytes,
    publish_preview,
    save_column_mapping,
    search_medicines,
    suggest_column_mapping,
    toggle_medicine_stock,
    update_medicine_price,
    format_selling_price,
)
from app.services.store_service import (
    StoreValidationError,
    get_admin_user,
    get_store_info,
    process_pharmacist_photo,
    update_admin_password,
    update_store_info,
    validate_store_fields,
)
from app.web import (
    apply_lang_cookie,
    get_client_ip,
    get_csrf_for_request,
    get_current_admin,
    read_upload_limited,
    resolve_lang,
    templates,
)

router = APIRouter(prefix="/admin")
login_limiter = SlidingWindowRateLimiter(max_attempts=8, window_seconds=300)
password_limiter = SlidingWindowRateLimiter(max_attempts=8, window_seconds=300)
transliterate_limiter = SlidingWindowRateLimiter(max_attempts=60, window_seconds=60)
upload_limiter = SlidingWindowRateLimiter(max_attempts=20, window_seconds=60)


def _verified_admin_username(request: Request) -> Optional[str]:
    settings = request.app.state.settings
    session_data = get_current_admin(request, settings)
    if not session_data:
        return None
    username, pw_ver = session_data
    user = get_admin_user(settings.db_target, username)
    if (
        not user
        or user.get("role") != "admin"
        or not pw_ver
        or pw_ver != password_version(user["password_hash"])
    ):
        return None
    return username


def _require_admin(request: Request) -> str:
    username = _verified_admin_username(request)
    if not username:
        raise HTTPException(status_code=303, headers={"Location": "/admin/login"})
    return username


def _check_csrf(request: Request, csrf_token: str) -> None:
    settings = request.app.state.settings
    session_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    if not verify_csrf_token(settings.secret_key, csrf_token, session_token):
        raise HTTPException(status_code=403, detail="Invalid or expired security token. Please refresh and try again.")


def _cleanup_old_temp_files(tmp_dir: Path, max_age_seconds: int = 3600) -> None:
    if not tmp_dir.exists():
        return
    now = time.time()
    for p in tmp_dir.glob("upload_*.json"):
        try:
            if now - p.stat().st_mtime > max_age_seconds:
                p.unlink(missing_ok=True)
        except OSError:
            pass


def _site_url_for_request(request: Request) -> str:
    settings = request.app.state.settings
    if settings.site_url:
        return settings.site_url
    return str(request.base_url).rstrip("/")


def _lang_ctx(request: Request, lang_param: Optional[str] = None) -> dict[str, Any]:
    active_lang = resolve_lang(request, lang_param)
    return {"lang": active_lang, "t": get_translations(active_lang)}


def _render_login_page(
    request: Request,
    *,
    error: str = "",
    status_code: int = 200,
    lang_param: Optional[str] = None,
) -> HTMLResponse:
    settings = request.app.state.settings
    resp = templates.TemplateResponse(
        request,
        "admin/login.html",
        {"csrf_token": create_csrf_token(settings.secret_key, ""), "error": error, **_lang_ctx(request, lang_param)},
        status_code=status_code,
    )
    return apply_lang_cookie(resp, settings, lang_param)


def _render_store_page(
    request: Request,
    *,
    msg: str = "",
    error: str = "",
    status_code: int = 200,
    lang_param: Optional[str] = None,
) -> HTMLResponse:
    settings = request.app.state.settings
    resp = templates.TemplateResponse(
        request,
        "admin/store.html",
        {
            "store": get_store_info(settings.db_target),
            "csrf_token": get_csrf_for_request(request, settings),
            "msg": msg,
            "error": error,
            **_lang_ctx(request, lang_param),
        },
        status_code=status_code,
    )
    return apply_lang_cookie(resp, settings, lang_param)


def _render_upload_page(
    request: Request,
    *,
    error: str = "",
    status_code: int = 200,
    lang_param: Optional[str] = None,
) -> HTMLResponse:
    settings = request.app.state.settings
    resp = templates.TemplateResponse(
        request,
        "admin/upload.html",
        {
            "store": get_store_info(settings.db_target),
            "saved_mapping": get_column_mapping(settings.db_target),
            "last_upload": get_last_upload(settings.db_target),
            "csrf_token": get_csrf_for_request(request, settings),
            "error": error,
            **_lang_ctx(request, lang_param),
        },
        status_code=status_code,
    )
    return apply_lang_cookie(resp, settings, lang_param)


def _render_preview_page(
    request: Request,
    *,
    token: str,
    preview_data: dict[str, Any],
    error: str = "",
    status_code: int = 200,
    lang_param: Optional[str] = None,
) -> HTMLResponse:
    settings = request.app.state.settings
    payload = preview_data["payload"]
    resp = templates.TemplateResponse(
        request,
        "admin/preview.html",
        {
            "store": get_store_info(settings.db_target),
            "token": token,
            "filename": preview_data["filename"],
            "summary": payload["summary"],
            "changes": payload["changes_sample"],
            "csrf_token": get_csrf_for_request(request, settings),
            "error": error,
            **_lang_ctx(request, lang_param),
        },
        status_code=status_code,
    )
    return apply_lang_cookie(resp, settings, lang_param)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, lang: Optional[str] = Query(default=None)):
    if _verified_admin_username(request):
        return RedirectResponse("/admin", status_code=303)
    resp = _render_login_page(request, lang_param=lang)
    if request.cookies.get(SESSION_COOKIE_NAME):
        resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
):
    settings = request.app.state.settings
    if not verify_csrf_token(settings.secret_key, csrf_token, ""):
        return _render_login_page(request, error="Session expired. Please sign in again.", status_code=403)

    client_ip = get_client_ip(request)
    if login_limiter.is_blocked(client_ip):
        return _render_login_page(
            request,
            error="Too many failed login attempts. Please wait 5 minutes and try again.",
            status_code=429,
        )

    user = get_admin_user(settings.db_target, username.strip())
    if not user or user.get("role") != "admin" or not verify_password(password, user["password_hash"]):
        login_limiter.record(client_ip)
        return _render_login_page(request, error="Invalid username or password.", status_code=401)

    login_limiter.reset(client_ip)
    token = create_session_token(settings.secret_key, user["username"], password_version(user["password_hash"]))
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.https_only,
    )
    return resp


@router.post("/logout")
def logout_submit(request: Request, csrf_token: str = Form(...)):
    _check_csrf(request, csrf_token)
    resp = RedirectResponse("/admin/login", status_code=303)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp


@router.get("", response_class=HTMLResponse)
def admin_dashboard(
    request: Request,
    q: str = Query(default="", max_length=120),
    status: str = Query(default="all"),
    page: int = Query(default=1, ge=1),
    msg: str = Query(default=""),
    lang: Optional[str] = Query(default=None),
):
    admin_username = _require_admin(request)
    settings = request.app.state.settings
    if status not in ("all", "in", "out"):
        status = "all"

    store = get_store_info(settings.db_target)
    admin_user = get_admin_user(settings.db_target, admin_username)
    last_upload = get_last_upload(settings.db_target)
    stock_age_days = get_stock_age_days(last_upload)
    counts = get_stock_counts(settings.db_target)
    medicines, total, page, total_pages = search_medicines(
        settings.db_target,
        query=q,
        status_filter=status,
        page=page,
        per_page=settings.items_per_page,
    )

    stock_reminder = False
    reminder_text = ""
    if last_upload is None:
        stock_reminder = True
        reminder_text = "No stock list has been uploaded yet. Upload your weekly CSV or Excel stock file."
    elif stock_age_days is not None and stock_age_days > settings.stock_reminder_days:
        stock_reminder = True
        reminder_text = (
            f"Reminder: Stock was last updated {stock_age_days} days ago. "
            "Please upload this week's stock list."
        )

    resp = templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            "store": store,
            "admin_user": admin_user,
            "last_upload": last_upload,
            "stock_age_days": stock_age_days,
            "stock_reminder": stock_reminder,
            "reminder_text": reminder_text,
            "counts": counts,
            "medicines": medicines,
            "total": total,
            "q": q,
            "status": status,
            "page": page,
            "total_pages": total_pages,
            "msg": msg,
            "csrf_token": get_csrf_for_request(request, settings),
            **_lang_ctx(request, lang),
        },
    )
    return apply_lang_cookie(resp, settings, lang)


@router.post("/medicines/{medicine_id}/toggle")
def toggle_medicine(
    request: Request,
    medicine_id: int,
    csrf_token: str = Form(...),
    q: str = Form(default=""),
    status: str = Form(default="all"),
    page: int = Form(default=1),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    settings = request.app.state.settings
    toggle_medicine_stock(settings.db_target, medicine_id)
    params = urlencode({"q": q, "status": status, "page": page, "msg": "toggled"})
    return RedirectResponse(f"/admin?{params}", status_code=303)


@router.post("/medicines/{medicine_id}/price")
def edit_medicine_price(
    request: Request,
    medicine_id: int,
    csrf_token: str = Form(...),
    selling_price: str = Form(default=""),
    q: str = Form(default=""),
    status: str = Form(default="all"),
    page: int = Form(default=1),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    settings = request.app.state.settings
    update_medicine_price(settings.db_target, medicine_id, format_selling_price(selling_price))
    params = urlencode({"q": q, "status": status, "page": page, "msg": "price_updated"})
    return RedirectResponse(f"/admin?{params}", status_code=303)


@router.get("/transliterate")
async def transliterate_endpoint(
    request: Request,
    text: str = Query(default="", max_length=400),
):
    _require_admin(request)
    if not transliterate_limiter.allow(get_client_ip(request)):
        raise HTTPException(status_code=429, detail="Rate limit exceeded.")
    cleaned = text.strip()
    if not cleaned:
        return JSONResponse({"hindi": ""})

    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            res = await client.get(
                "https://inputtools.google.com/request",
                params={"text": cleaned, "itc": "hi-t-i0-und", "num": "1", "cp": "0", "cs": "1", "ie": "utf-8", "oe": "utf-8"},
            )
            if res.status_code == 200:
                data = res.json()
                if isinstance(data, list) and len(data) >= 2 and data[0] == "SUCCESS":
                    candidates = data[1]
                    if candidates and candidates[0] and len(candidates[0]) >= 2 and candidates[0][1]:
                        return JSONResponse({"hindi": candidates[0][1][0]})
    except Exception:
        pass

    return JSONResponse({"hindi": transliterate_to_hindi(cleaned)})


@router.get("/store", response_class=HTMLResponse)
def edit_store_page(request: Request, msg: str = Query(default=""), lang: Optional[str] = Query(default=None)):
    _require_admin(request)
    return _render_store_page(request, msg=msg, lang_param=lang)


@router.post("/store")
async def edit_store_submit(
    request: Request,
    csrf_token: str = Form(...),
    pharmacy_name: str = Form(...),
    pharmacy_name_hi: str = Form(default=""),
    form20_number: str = Form(...),
    form21_number: str = Form(...),
    licence_holder: str = Form(...),
    licence_holder_hi: str = Form(default=""),
    licence_holder_address: str = Form(...),
    licence_holder_address_hi: str = Form(default=""),
    premises_address: str = Form(...),
    premises_address_hi: str = Form(default=""),
    pharmacist_name: str = Form(...),
    pharmacist_name_hi: str = Form(default=""),
    pharmacist_reg_no: str = Form(...),
    phone: str = Form(...),
    store_timing: str = Form(default=""),
    store_timing_hi: str = Form(default=""),
    map_url: str = Form(default=""),
    remove_photo: str = Form(default=""),
    pharmacist_photo: Optional[UploadFile] = File(default=None),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    settings = request.app.state.settings

    try:
        clean_map_url = validate_store_fields(
            pharmacy_name=pharmacy_name,
            form20_number=form20_number,
            form21_number=form21_number,
            licence_holder=licence_holder,
            licence_holder_address=licence_holder_address,
            premises_address=premises_address,
            pharmacist_name=pharmacist_name,
            pharmacist_reg_no=pharmacist_reg_no,
            phone=phone,
            map_url=map_url,
        )

        photo_filename: Optional[str] = None
        photo_bytes: Optional[bytes] = None
        if remove_photo == "1":
            photo_filename = ""
            photo_bytes = b""
        elif pharmacist_photo and pharmacist_photo.filename:
            raw = await read_upload_limited(pharmacist_photo, settings.max_photo_bytes)
            photo_filename, photo_bytes = process_pharmacist_photo(
                raw, settings.media_dir, max_bytes=settings.max_photo_bytes
            )
    except (StoreValidationError, ValueError) as exc:
        return _render_store_page(request, error=str(exc), status_code=400)

    update_store_info(
        settings.db_target,
        pharmacy_name=pharmacy_name,
        pharmacy_name_hi=pharmacy_name_hi,
        form20_number=form20_number,
        form21_number=form21_number,
        licence_holder=licence_holder,
        licence_holder_hi=licence_holder_hi,
        licence_holder_address=licence_holder_address,
        licence_holder_address_hi=licence_holder_address_hi,
        premises_address=premises_address,
        premises_address_hi=premises_address_hi,
        pharmacist_name=pharmacist_name,
        pharmacist_name_hi=pharmacist_name_hi,
        pharmacist_reg_no=pharmacist_reg_no,
        phone=phone,
        store_timing=store_timing,
        store_timing_hi=store_timing_hi,
        map_url=clean_map_url,
        pharmacist_photo=photo_filename,
        pharmacist_photo_data=photo_bytes,
    )
    return RedirectResponse("/admin/store?msg=saved", status_code=303)


@router.post("/password")
def change_password_submit(
    request: Request,
    csrf_token: str = Form(...),
    current_password: str = Form(...),
    new_password: str = Form(...),
    confirm_password: str = Form(...),
):
    admin_username = _require_admin(request)
    _check_csrf(request, csrf_token)
    settings = request.app.state.settings

    client_ip = get_client_ip(request)
    if password_limiter.is_blocked(client_ip):
        return _render_store_page(
            request,
            error="Too many password change attempts. Please wait 5 minutes and try again.",
            status_code=429,
        )

    user = get_admin_user(settings.db_target, admin_username)
    if not user or not verify_password(current_password, user["password_hash"]):
        password_limiter.record(client_ip)
        return _render_store_page(request, error="Current password is incorrect.", status_code=400)

    if len(new_password) < 8:
        return _render_store_page(request, error="New password must be at least 8 characters.", status_code=400)

    if new_password != confirm_password:
        return _render_store_page(request, error="New password and confirmation do not match.", status_code=400)

    new_hash = hash_password(new_password)
    update_admin_password(settings.db_target, admin_username, new_hash)
    token = create_session_token(settings.secret_key, admin_username, password_version(new_hash))
    resp = RedirectResponse("/admin/store?msg=password_saved", status_code=303)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.https_only,
    )
    return resp


@router.get("/upload", response_class=HTMLResponse)
def upload_page(request: Request, lang: Optional[str] = Query(default=None)):
    _require_admin(request)
    return _render_upload_page(request, lang_param=lang)


@router.post("/upload")
async def upload_file_submit(
    request: Request,
    csrf_token: str = Form(...),
    remap: str = Form(default=""),
    stock_file: UploadFile = File(...),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    if not upload_limiter.allow(get_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many uploads. Please wait a minute and try again.")
    settings = request.app.state.settings
    _cleanup_old_temp_files(settings.tmp_dir)

    filename = Path(stock_file.filename or "stock.csv").name
    try:
        raw = await read_upload_limited(stock_file, settings.max_upload_bytes)
        headers, records = parse_spreadsheet_bytes(filename, raw)
    except (ValueError, StockImportError) as exc:
        return _render_upload_page(request, error=str(exc), status_code=400)

    saved_mapping = get_column_mapping(settings.db_target)
    if saved_mapping and remap != "1":
        brand_col = saved_mapping["brand_col"]
        generic_col = saved_mapping["generic_col"]
        manufacturer_col = saved_mapping["manufacturer_col"]
        quantity_col = saved_mapping["quantity_col"]
        price_col = saved_mapping.get("price_col", "")
        all_present = (
            brand_col in headers
            and quantity_col in headers
            and (not generic_col or generic_col in headers)
            and (not manufacturer_col or manufacturer_col in headers)
            and (not price_col or price_col in headers)
        )
        if all_present:
            try:
                preview = build_sanitized_preview(
                    settings.db_target,
                    filename,
                    records,
                    brand_col=brand_col,
                    generic_col=generic_col,
                    manufacturer_col=manufacturer_col,
                    quantity_col=quantity_col,
                    price_col=price_col,
                )
                return RedirectResponse(f"/admin/upload/preview/{preview.token}", status_code=303)
            except StockImportError as exc:
                return _render_upload_page(request, error=str(exc), status_code=400)

    safe_headers = [h for h in headers if not is_sensitive_header(h)] or headers
    suggestions = suggest_column_mapping(safe_headers)
    if saved_mapping:
        for k in ("brand_col", "generic_col", "manufacturer_col", "quantity_col", "price_col"):
            if saved_mapping.get(k) in safe_headers:
                suggestions[k] = saved_mapping[k]

    temp_token = secrets.token_urlsafe(20)
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = settings.tmp_dir / f"upload_{temp_token}.json"
    sanitized_records = [{h: row.get(h, "") for h in safe_headers} for row in records]
    temp_path.write_text(
        json.dumps({"filename": filename, "headers": safe_headers, "records": sanitized_records}),
        encoding="utf-8",
    )

    return templates.TemplateResponse(
        request,
        "admin/map_columns.html",
        {
            "store": get_store_info(settings.db_target),
            "temp_token": temp_token,
            "filename": filename,
            "headers": safe_headers,
            "suggestions": suggestions,
            "sample_rows": sanitized_records[:3],
            "row_count": len(sanitized_records),
            "csrf_token": get_csrf_for_request(request, settings),
            "error": "",
            **_lang_ctx(request),
        },
    )


@router.post("/upload/map")
def map_columns_submit(
    request: Request,
    csrf_token: str = Form(...),
    temp_token: str = Form(...),
    brand_col: str = Form(...),
    generic_col: str = Form(default=""),
    manufacturer_col: str = Form(default=""),
    quantity_col: str = Form(...),
    price_col: str = Form(default=""),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    if not upload_limiter.allow(get_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many uploads. Please wait a minute and try again.")
    settings = request.app.state.settings

    safe_token = "".join(ch for ch in temp_token if ch.isalnum() or ch in "-_")
    temp_path = settings.tmp_dir / f"upload_{safe_token}.json"
    if not temp_path.is_file():
        return RedirectResponse("/admin/upload", status_code=303)

    data = json.loads(temp_path.read_text(encoding="utf-8"))
    headers = data["headers"]
    records = data["records"]
    filename = data["filename"]

    try:
        if brand_col not in headers or quantity_col not in headers:
            raise StockImportError("Please select valid Brand Name and Quantity/Stock columns.")
        if generic_col and generic_col not in headers:
            generic_col = ""
        if manufacturer_col and manufacturer_col not in headers:
            manufacturer_col = ""
        if price_col and price_col not in headers:
            price_col = ""

        preview = build_sanitized_preview(
            settings.db_target,
            filename,
            records,
            brand_col=brand_col,
            generic_col=generic_col,
            manufacturer_col=manufacturer_col,
            quantity_col=quantity_col,
            price_col=price_col,
        )
        save_column_mapping(
            settings.db_target,
            brand_col=brand_col,
            generic_col=generic_col,
            manufacturer_col=manufacturer_col,
            quantity_col=quantity_col,
            price_col=price_col,
        )
        temp_path.unlink(missing_ok=True)
        return RedirectResponse(f"/admin/upload/preview/{preview.token}", status_code=303)
    except StockImportError as exc:
        return templates.TemplateResponse(
            request,
            "admin/map_columns.html",
            {
                "temp_token": safe_token,
                "filename": filename,
                "headers": headers,
                "suggestions": {
                    "brand_col": brand_col,
                    "generic_col": generic_col,
                    "manufacturer_col": manufacturer_col,
                    "quantity_col": quantity_col,
                    "price_col": price_col,
                },
                "sample_rows": records[:3],
                "row_count": len(records),
                "csrf_token": get_csrf_for_request(request, settings),
                "error": str(exc),
                "store": get_store_info(settings.db_target),
                **_lang_ctx(request),
            },
            status_code=400,
        )


@router.get("/upload/preview/{token}", response_class=HTMLResponse)
def preview_upload_page(
    request: Request,
    token: str,
    error: str = Query(default=""),
    lang: Optional[str] = Query(default=None),
):
    _require_admin(request)
    settings = request.app.state.settings
    preview_data = get_preview(settings.db_target, token)
    if not preview_data:
        return RedirectResponse("/admin/upload", status_code=303)
    return _render_preview_page(request, token=token, preview_data=preview_data, error=error, lang_param=lang)


@router.post("/upload/publish/{token}")
def publish_upload_submit(
    request: Request,
    token: str,
    csrf_token: str = Form(...),
    confirm_high_out: str = Form(default=""),
):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    settings = request.app.state.settings

    preview_data = get_preview(settings.db_target, token)
    if not preview_data:
        return RedirectResponse("/admin/upload", status_code=303)

    if preview_data["payload"]["summary"].get("warn_high_out_of_stock") and confirm_high_out != "1":
        return _render_preview_page(
            request,
            token=token,
            preview_data=preview_data,
            error="Please tick the confirmation checkbox before publishing this large out-of-stock update.",
            status_code=400,
        )

    try:
        publish_preview(settings.db_target, token)
    except StockImportError as exc:
        return _render_upload_page(request, error=str(exc), status_code=400)
    return RedirectResponse("/admin?msg=published", status_code=303)


@router.post("/upload/cancel/{token}")
def cancel_upload_submit(request: Request, token: str, csrf_token: str = Form(...)):
    _require_admin(request)
    _check_csrf(request, csrf_token)
    delete_preview(request.app.state.settings.db_target, token)
    return RedirectResponse("/admin/upload", status_code=303)


@router.get("/qr", response_class=HTMLResponse)
def qr_page(request: Request, lang: Optional[str] = Query(default=None)):
    _require_admin(request)
    settings = request.app.state.settings
    store = get_store_info(settings.db_target)
    site_url = _site_url_for_request(request)
    resp = templates.TemplateResponse(
        request,
        "admin/qr.html",
        {"store": store, "site_url": site_url, "qr_svg": generate_qr_svg(site_url), **_lang_ctx(request, lang)},
    )
    return apply_lang_cookie(resp, settings, lang)


@router.get("/qr.png")
def qr_png(request: Request):
    _require_admin(request)
    site_url = _site_url_for_request(request)
    return Response(
        content=generate_qr_png(site_url),
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="pharmacy-qr.png"'},
    )
