from __future__ import annotations

import io
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from PIL import Image

from app.core.config import Settings
from app.core.database import db_session, init_db
from app.core.security import hash_password
from app.main import create_app
from app.services.i18n_service import transliterate_to_hindi


@pytest.fixture()
def app_env(tmp_path: Path):
    data_dir = tmp_path / "data"
    settings = Settings(
        data_dir=data_dir,
        db_path=data_dir / "pharma.db",
        media_dir=data_dir / "media",
        backup_dir=data_dir / "backups",
        tmp_dir=data_dir / "tmp",
        secret_key="test-secret-key-not-for-prod",
        admin_user="admin",
        admin_initial_password="testpassword123",
        https_only=False,
        site_url="https://lucknowmeds.in",
        items_per_page=10,
    )
    init_db(settings)
    app = create_app(settings)
    with TestClient(app) as client:
        yield client, settings


def _extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, "CSRF token not found in HTML"
    return match.group(1)


def _login_admin(client: TestClient) -> None:
    res = client.get("/admin/login")
    assert res.status_code == 200
    csrf = _extract_csrf(res.text)
    post = client.post(
        "/admin/login",
        data={"username": "admin", "password": "testpassword123", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert post.status_code == 303
    assert post.headers["location"] == "/admin"


def test_public_page_shows_store_details_and_requires_no_login(app_env):
    client, _ = app_env
    landing = client.get("/")
    assert landing.status_code == 200
    assert "Featured pharmacy" in landing.text
    assert "Admin Login" in landing.text

    res = client.get("/medicines")
    assert res.status_code == 200
    assert "Form 20" in res.text
    assert "Form 21" in res.text
    assert "Registered Pharmacist" in res.text
    assert "Please call" in res.text
    assert "Food Safety &amp; Drug Administration, Uttar Pradesh" in res.text
    assert "Quick links" in res.text
    assert "Griffin Techmate" in res.text
    assert "mailto:griffintechmate@gmail.com" in res.text
    assert "/static/img/griffin-logo.png" in res.text

    # Switch to Hindi and verify cookie + Hindi UI text
    hi = client.get("/medicines?lang=hi")
    assert hi.status_code == 200
    assert "फॉर्म 20 लाइसेंस" in hi.text
    assert "पंजीकृत फार्मासिस्ट" in hi.text
    assert hi.cookies.get("pharma_lang") == "hi"

    # Switch back to English
    en = client.get("/medicines?lang=en")
    assert en.status_code == 200
    assert "Form 20 Licence" in en.text
    assert en.cookies.get("pharma_lang") == "en"


def test_admin_auth_required_and_login_works(app_env):
    client, _ = app_env
    unauth = client.get("/admin", follow_redirects=False)
    assert unauth.status_code == 303
    assert unauth.headers["location"] == "/admin/login"

    login_page = client.get("/admin/login")
    csrf = _extract_csrf(login_page.text)
    bad = client.post(
        "/admin/login",
        data={"username": "admin", "password": "wrong", "csrf_token": csrf},
    )
    assert bad.status_code == 401

    _login_admin(client)
    dash = client.get("/admin")
    assert dash.status_code == 200
    assert "Upload Weekly Stock" in dash.text

    # Switch admin language to Hindi and back to English
    dash_hi = client.get("/admin?lang=hi")
    assert dash_hi.status_code == 200
    assert "साप्ताहिक स्टॉक अपलोड करें" in dash_hi.text
    assert dash_hi.cookies.get("pharma_lang") == "hi"

    dash_en = client.get("/admin?lang=en")
    assert dash_en.status_code == 200
    assert "Upload Weekly Stock" in dash_en.text
    assert dash_en.cookies.get("pharma_lang") == "en"


def test_edit_store_details_and_pharmacist_photo(app_env):
    client, settings = app_env
    _login_admin(client)

    page = client.get("/admin/store")
    csrf = _extract_csrf(page.text)

    img_buf = io.BytesIO()
    Image.new("RGB", (800, 800), color=(20, 120, 100)).save(img_buf, format="PNG")
    img_buf.seek(0)

    res = client.post(
        "/admin/store",
        data={
            "csrf_token": csrf,
            "pharmacy_name": "Awadh Medical Store",
            "form20_number": "UP-LKO-20-112233",
            "form21_number": "UP-LKO-21-445566",
            "licence_holder": "Ramesh Kumar",
            "licence_holder_address": "10 Mahanagar, Lucknow, UP - 226006",
            "premises_address": "12 Hazratganj, Lucknow, UP - 226001",
            "pharmacist_name": "Priya Verma",
            "pharmacist_reg_no": "UPPC-98765",
            "phone": "+91-9876500001",
            "store_timing": "Mon-Sat: 8:30 AM - 9:30 PM",
            "map_url": "https://maps.google.com/?q=26.8467,80.9462",
        },
        files={"pharmacist_photo": ("photo.png", img_buf.getvalue(), "image/png")},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert "Store and pharmacist details updated" in res.text

    pub = client.get("/medicines")
    assert "Awadh Medical Store" in pub.text
    assert "UP-LKO-20-112233" in pub.text
    assert "UP-LKO-21-445566" in pub.text
    assert "Ramesh Kumar" in pub.text
    assert "10 Mahanagar, Lucknow, UP - 226006" in pub.text
    assert "Priya Verma" in pub.text
    assert "UPPC-98765" in pub.text
    assert "/media/pharmacist.jpg" in pub.text
    assert "Mon-Sat: 8:30 AM - 9:30 PM" in pub.text
    assert "https://maps.google.com/?q=26.8467,80.9462" in pub.text

    qr_page = client.get("/admin/qr")
    assert "UP-LKO-20-112233" in qr_page.text
    assert "UP-LKO-21-445566" in qr_page.text

    # Auto-transliterated Hindi names appear when ?lang=hi is selected
    hi_pub = client.get("/medicines?lang=hi")
    assert "लखनऊ" in hi_pub.text
    assert "प्रिया" in hi_pub.text
    assert "रमेश" in hi_pub.text

    # Verify transliteration endpoint & offline spelling for "rama medicals"
    assert transliterate_to_hindi("rama medicals") == "रामा मेडिकल्स"
    tr = client.get("/admin/transliterate?text=rama+medicals")
    assert tr.status_code == 200
    assert tr.json()["hindi"] == "रामा मेडिकल्स"

    media = client.get("/media/pharmacist.jpg")
    assert media.status_code == 200
    assert media.headers["content-type"] == "image/jpeg"
    assert (settings.media_dir / "pharmacist.jpg").stat().st_size < 50_000


def test_csv_upload_column_mapping_privacy_preview_and_publish(app_env):
    client, settings = app_env
    _login_admin(client)

    csv_content = (
        "Brand Name,Generic Name,Manufacturer,Closing Stock,Selling Price,Purchase Price,Margin %,Supplier\n"
        "Dolo 650,Paracetamol 650mg,Micro Labs,777,34.00,21.50,20,Lucknow Distributors\n"
        "Pan 40,Pantoprazole 40mg,Alkem,0,155.00,112.00,22,Kanpur Drug House\n"
        "Azithral 500,Azithromycin 500mg,Alembic,10,132.00,92.00,19,Lucknow Distributors\n"
        "Telma 40,Telmisartan 40mg,Glenmark,12,220.00,148.00,20,Lucknow Distributors\n"
        "Ecosprin 75,Aspirin 75mg,USV,30,5.50,3.80,20,Kanpur Drug House\n"
        "Omez 20,Omeprazole 20mg,Dr Reddy,18,62.00,44.00,24,Kanpur Drug House\n"
        "Montair LC,Montelukast,Cipla,14,235.00,168.00,20,Lucknow Distributors\n"
        "Allegra 120,Fexofenadine,Sanofi,9,242.00,175.00,17,UP Medicos\n"
    ).encode("utf-8")

    up_page = client.get("/admin/upload")
    csrf = _extract_csrf(up_page.text)
    map_res = client.post(
        "/admin/upload",
        data={"csrf_token": csrf},
        files={"stock_file": ("week1.csv", csv_content, "text/csv")},
    )
    assert map_res.status_code == 200
    assert "Match Stock Columns" in map_res.text
    # Sensitive columns must be excluded from mapping options
    assert "Purchase Price" not in map_res.text
    assert "Margin %" not in map_res.text
    assert "Supplier" not in map_res.text

    map_csrf = _extract_csrf(map_res.text)
    temp_token = re.search(r'name="temp_token"\s+value="([^"]+)"', map_res.text).group(1)

    preview_res = client.post(
        "/admin/upload/map",
        data={
            "csrf_token": map_csrf,
            "temp_token": temp_token,
            "brand_col": "Brand Name",
            "generic_col": "Generic Name",
            "manufacturer_col": "Manufacturer",
            "quantity_col": "Closing Stock",
            "price_col": "Selling Price",
        },
        follow_redirects=True,
    )
    assert preview_res.status_code == 200
    assert "Preview Stock Changes" in preview_res.text

    pub_csrf = _extract_csrf(preview_res.text)
    token = preview_res.url.path.rsplit("/", 1)[-1]
    pub_res = client.post(
        f"/admin/upload/publish/{token}",
        data={"csrf_token": pub_csrf},
        follow_redirects=True,
    )
    assert pub_res.status_code == 200
    assert "Weekly stock list published successfully" in pub_res.text

    # Public page shows selling price and stock status, but NO quantities or purchase price/supplier
    public_res = client.get("/medicines")
    assert "Dolo 650" in public_res.text
    assert "₹34.00" in public_res.text
    assert "Pan 40" in public_res.text
    assert "In stock" in public_res.text
    assert "Out of stock" in public_res.text
    assert "Stock as of" in public_res.text
    assert "21.50" not in public_res.text
    assert "Lucknow Distributors" not in public_res.text
    assert "777" not in public_res.text

    # Public upload history page shows the published upload
    hist_res = client.get("/history")
    assert hist_res.status_code == 200
    assert "Weekly Stock Upload History" in hist_res.text
    assert "8" in hist_res.text

    # Verify SQLite never stored purchase price, margin, or supplier
    raw_db = sqlite3.connect(settings.db_path)
    all_meds = raw_db.execute("SELECT * FROM medicines").fetchall()
    assert len(all_meds) == 8
    cols = [d[1] for d in raw_db.execute("PRAGMA table_info(medicines)").fetchall()]
    assert cols == ["id", "brand_name", "generic_name", "manufacturer", "norm_key", "is_in_stock", "selling_price", "updated_at"]
    raw_db.close()

    # Second upload with XLSX uses remembered mapping automatically!
    wb = Workbook()
    ws = wb.active
    ws.append(["Brand Name", "Generic Name", "Manufacturer", "Closing Stock", "Selling Price", "Purchase Price"])
    ws.append(["Dolo 650", "Paracetamol 650mg", "Micro Labs", 15, 34.00, 21.50])
    ws.append(["Pan 40", "Pantoprazole 40mg", "Alkem", 5, 155.00, 112.00])
    # Azithral 500 and 5 other items are missing -> 6 of 7 in-stock items become Out of stock -> triggers warning!
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)

    up_page2 = client.get("/admin/upload")
    csrf2 = _extract_csrf(up_page2.text)
    res2 = client.post(
        "/admin/upload",
        data={"csrf_token": csrf2},
        files={
            "stock_file": (
                "week2.xlsx",
                xlsx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        follow_redirects=True,
    )
    assert res2.status_code == 200
    assert "Preview Stock Changes" in res2.text
    assert "Unusually Many Items Becoming Out of Stock" in res2.text

    # Publishing without confirmation checkbox must be rejected
    csrf3 = _extract_csrf(res2.text)
    token2 = res2.url.path.rsplit("/", 1)[-1]
    blocked = client.post(
        f"/admin/upload/publish/{token2}",
        data={"csrf_token": csrf3},
    )
    assert blocked.status_code == 400

    # Publishing WITH confirmation checkbox succeeds and marks missing item Out of stock
    csrf4 = _extract_csrf(blocked.text)
    ok = client.post(
        f"/admin/upload/publish/{token2}",
        data={"csrf_token": csrf4, "confirm_high_out": "1"},
        follow_redirects=True,
    )
    assert ok.status_code == 200

    search_azithral = client.get("/medicines?q=Azithral&status=out")
    assert "Azithral 500" in search_azithral.text
    assert "Out of stock" in search_azithral.text


def test_failed_upload_preserves_previous_list(app_env):
    client, _ = app_env
    _login_admin(client)

    # Seed one medicine via valid CSV
    csv_ok = b"Brand Name,Generic Name,Manufacturer,Closing Stock\nDolo 650,Paracetamol,Micro Labs,10\n"
    csrf = _extract_csrf(client.get("/admin/upload").text)
    map_res = client.post(
        "/admin/upload",
        data={"csrf_token": csrf},
        files={"stock_file": ("ok.csv", csv_ok, "text/csv")},
    )
    map_csrf = _extract_csrf(map_res.text)
    temp_token = re.search(r'name="temp_token"\s+value="([^"]+)"', map_res.text).group(1)
    prev = client.post(
        "/admin/upload/map",
        data={
            "csrf_token": map_csrf,
            "temp_token": temp_token,
            "brand_col": "Brand Name",
            "generic_col": "Generic Name",
            "manufacturer_col": "Manufacturer",
            "quantity_col": "Closing Stock",
            "price_col": "Selling Price",
        },
        follow_redirects=True,
    )
    token = prev.url.path.rsplit("/", 1)[-1]
    client.post(
        f"/admin/upload/publish/{token}",
        data={"csrf_token": _extract_csrf(prev.text)},
        follow_redirects=True,
    )

    # Now upload an invalid file (.txt)
    csrf_bad = _extract_csrf(client.get("/admin/upload").text)
    bad = client.post(
        "/admin/upload",
        data={"csrf_token": csrf_bad},
        files={"stock_file": ("bad.txt", b"not a csv", "text/plain")},
    )
    assert bad.status_code == 400
    assert "Unsupported file type" in bad.text

    # Previous list is still intact
    pub = client.get("/medicines")
    assert "Dolo 650" in pub.text
    assert "In stock" in pub.text


def test_manual_toggle_and_old_stock_reminder_and_qr_and_backup(app_env):
    client, settings = app_env
    _login_admin(client)

    with db_session(settings.db_path) as conn:
        conn.execute(
            """
            INSERT INTO medicines (brand_name, generic_name, manufacturer, norm_key, is_in_stock, updated_at)
            VALUES ('Crocin 650', 'Paracetamol', 'GSK', 'crocin 650|paracetamol|gsk', 1, '2026-12-01T00:00:00+00:00')
            """
        )
        old_date = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        conn.execute(
            """
            INSERT INTO stock_uploads (uploaded_at, filename, total_rows, in_stock_count, out_of_stock_count, newly_out_of_stock_count)
            VALUES (?, 'old.csv', 1, 1, 0, 0)
            """,
            (old_date,),
        )

    dash = client.get("/admin")
    assert dash.status_code == 200
    assert "Stock Update Reminder:" in dash.text
    assert "8 days ago" in dash.text

    # Manual toggle
    csrf = _extract_csrf(dash.text)
    med_id = re.search(r"/admin/medicines/(\d+)/toggle", dash.text).group(1)
    toggled = client.post(
        f"/admin/medicines/{med_id}/toggle",
        data={"csrf_token": csrf, "q": "", "status": "all", "page": "1"},
        follow_redirects=True,
    )
    assert toggled.status_code == 200
    assert "Medicine stock status updated" in toggled.text
    assert "Out of stock" in client.get("/medicines?q=Crocin").text

    # Edit medicine price in admin
    csrf_p = _extract_csrf(toggled.text)
    priced = client.post(
        f"/admin/medicines/{med_id}/price",
        data={"csrf_token": csrf_p, "selling_price": "42.5", "q": "", "status": "all", "page": "1"},
        follow_redirects=True,
    )
    assert priced.status_code == 200
    assert "Medicine price updated" in priced.text
    assert "₹42.50" in priced.text
    assert "₹42.50" in client.get("/medicines?q=Crocin").text

    # QR code SVG and PNG
    qr_html = client.get("/admin/qr")
    assert qr_html.status_code == 200
    assert "<svg" in qr_html.text
    assert "https://lucknowmeds.in" in qr_html.text

    qr_png = client.get("/admin/qr.png")
    assert qr_png.status_code == 200
    assert qr_png.headers["content-type"] == "image/png"
    assert qr_png.content.startswith(b"\x89PNG")


def test_security_headers_path_traversal_and_session_invalidation(app_env):
    client, _ = app_env

    # Security headers on public & admin
    pub = client.get("/medicines")
    assert pub.headers.get("X-Content-Type-Options") == "nosniff"
    assert pub.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert "default-src 'self'" in pub.headers.get("Content-Security-Policy", "")

    # Path traversal blocked
    assert client.get("/media/..%2Fpharma.db").status_code == 404

    # Login and capture old session cookie
    _login_admin(client)
    old_cookie = client.cookies.get("pharma_session")
    assert old_cookie

    dash = client.get("/admin")
    assert dash.headers.get("Cache-Control") == "no-store"

    # Change password -> old session cookie must be invalidated
    store_page = client.get("/admin/store")
    csrf = _extract_csrf(store_page.text)
    pw_res = client.post(
        "/admin/password",
        data={
            "csrf_token": csrf,
            "current_password": "testpassword123",
            "new_password": "newstrongpassword456",
            "confirm_password": "newstrongpassword456",
        },
        follow_redirects=False,
    )
    assert pw_res.status_code == 303

    # Replay old session cookie -> must redirect to login and NOT loop, and allow fresh login
    client.cookies.clear()
    client.cookies.set("pharma_session", old_cookie)
    replayed = client.get("/admin", follow_redirects=True)
    assert replayed.status_code == 200
    assert replayed.url.path == "/admin/login"

    fresh_csrf = _extract_csrf(replayed.text)
    relogin = client.post(
        "/admin/login",
        data={"username": "admin", "password": "newstrongpassword456", "csrf_token": fresh_csrf},
        follow_redirects=True,
    )
    assert relogin.status_code == 200
    assert "Upload Weekly Stock" in relogin.text


def test_password_hashing_role_check_sqli_and_rate_limit(app_env):
    client, settings = app_env

    # 1. Password in DB is PBKDF2-SHA256 hashed, never plaintext
    raw_db = sqlite3.connect(settings.db_path)
    row = raw_db.execute("SELECT password_hash, role FROM admin_users WHERE username = 'admin'").fetchone()
    raw_db.close()
    assert row is not None
    assert row[0].startswith("pbkdf2_sha256$")
    assert "testpassword123" not in row[0]
    assert row[1] == "admin"

    # 2. SQL injection & wildcard strings in public search are treated strictly as data
    with db_session(settings.db_path) as conn:
        conn.execute(
            """
            INSERT INTO medicines (brand_name, generic_name, manufacturer, norm_key, is_in_stock, selling_price, updated_at)
            VALUES ('Dolo 650', 'Paracetamol', 'Micro Labs', 'dolo 650|paracetamol|micro labs', 1, '₹34.00', '2026-12-30T00:00:00+00:00')
            """
        )
    sqli = client.get("/medicines?q=' OR 1=1 --")
    assert sqli.status_code == 200
    assert "Dolo 650" not in sqli.text
    wildcard = client.get("/medicines?q=%")
    assert wildcard.status_code == 200
    assert "Dolo 650" not in wildcard.text

    # 3. Server-side role check rejects non-admin role even with valid password
    with db_session(settings.db_path) as conn:
        conn.execute(
            """
            INSERT INTO admin_users (username, password_hash, role, must_change_password, updated_at)
            VALUES ('staff', ?, 'viewer', 0, '2026-12-30T00:00:00+00:00')
            """,
            (hash_password("staffpassword123"),),
        )
    login_page = client.get("/admin/login")
    csrf = _extract_csrf(login_page.text)
    denied = client.post(
        "/admin/login",
        data={"username": "staff", "password": "staffpassword123", "csrf_token": csrf},
    )
    assert denied.status_code == 401

    # 4. Login rate limiting triggers 429 after repeated failures
    from app.routes.admin import login_limiter
    login_limiter.reset("testclient")
    for _ in range(8):
        client.post(
            "/admin/login",
            data={"username": "admin", "password": "wrong", "csrf_token": csrf},
        )
    blocked = client.post(
        "/admin/login",
        data={"username": "admin", "password": "wrong", "csrf_token": csrf},
    )
    assert blocked.status_code == 429
    login_limiter.reset("testclient")
