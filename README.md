# Retail Medical Store Website (Uttar Pradesh)

Mobile-first, server-rendered web portal for a retail medical store in Uttar Pradesh, India, built with **FastAPI**, **Jinja2**, and **SQLite**.

## Project Structure

```text
├── app/
│   ├── core/                  # Environment config (.env), SQLite setup/migrations, auth & rate limiters
│   │   ├── config.py
│   │   ├── database.py
│   │   └── security.py
│   ├── services/              # Business logic separated from HTTP routes & templates
│   │   ├── i18n_service.py    # English/Hindi translations & Roman-to-Devanagari transliterator
│   │   ├── qr_service.py      # Counter QR SVG/PNG generation
│   │   ├── stock_service.py   # CSV/XLSX parsing, column mapping, preview, publish, search
│   │   └── store_service.py   # Store validation, details CRUD, pharmacist photo processing
│   ├── routes/                # Thin FastAPI route controllers
│   │   ├── public.py          # Public store & stock page, media serving, /health
│   │   └── admin.py           # Auth, store/map editor, stock upload/preview, QR poster
│   ├── templates/             # Jinja2 HTML views + reusable partials/
│   ├── static/                # Zero-dependency CSS & lightweight admin JS
│   ├── main.py                # App factory, security headers, global error handlers
│   └── web.py                 # Template engine, IST filters, request/upload helpers
├── scripts/
│   ├── backup_db.py           # Hot SQLite backup with retention pruning
│   └── set_admin_password.py  # CLI admin password setter
├── deploy/                    # Caddyfile (HTTPS) & systemd service unit
├── .github/workflows/ci.yml   # GitHub Actions CI (Python 3.12 & 3.13 + pytest)
├── .env.example               # Environment configuration template
├── sample_stock.csv           # Sample weekly stock CSV
└── tests/test_app.py          # End-to-end & security test suite
```

## Features
- **Public Page (`/`, no login)**: Bilingual **English / हिंदी** switcher, pharmacy name, Form 20 & Form 21 licence numbers, licence holder name & address, premises address, optional Google Maps directions link, registered pharmacist details & photo, click-to-call phone link, UP FSDA footer disclosure, and paginated server-side stock search (`In stock` / `Out of stock` + selling price).
- **Admin Area (`/admin`)**:
  - PBKDF2-SHA256 password hashing, server-side `role == 'admin'` verification, signed `HttpOnly` cookies, session invalidation on password change, CSRF protection, and per-IP sliding-window rate limiting.
  - Edit store & pharmacist details with live English-to-Hindi auto-transliteration, interactive OpenStreetMap location picker, and automatic photo resizing.
  - Weekly CSV / Excel (`.xlsx`) upload with remembered column matching, preview before publishing, high out-of-stock warning, and atomic publish (failed uploads keep the previous stock list intact).
  - Manual In-stock / Out-of-stock toggle and inline price editing per medicine, >6-day stock age reminder, and printable billing counter QR code (`/admin/qr`).
- **Privacy**: Purchase price (`PTR`/`PTS`), margin, and supplier columns are never stored or displayed.

---

## Local Setup

1. **Create a virtual environment and install dependencies**:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux / macOS:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` as needed (set `PHARMA_SECRET_KEY` and `PHARMA_ADMIN_PASSWORD` for production).

3. **Set an admin password** (if not set via `.env`):
   ```bash
   python scripts/set_admin_password.py
   ```

4. **Run the server**:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   Open `http://localhost:8000` for the public page and `http://localhost:8000/admin` for the admin area.

5. **Run tests**:
   ```bash
   pytest -v
   ```

---

## Production Deployment (Ubuntu / Debian + HTTPS + Daily Backups)

1. **Copy the project to `/opt/pharma` and create persistent data directory**:
   ```bash
   sudo mkdir -p /opt/pharma /var/lib/pharma/backups
   sudo chown -R www-data:www-data /var/lib/pharma
   ```
   Create the virtualenv in `/opt/pharma/.venv` and `pip install -r requirements.txt`.

2. **Configure environment & systemd service**:
   Edit `deploy/pharma.service`:
   - Set `PHARMA_SITE_URL` to your `https://` domain (used for the counter QR code).
   - Set `PHARMA_SECRET_KEY` to a random string (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`).
   - Keep `PHARMA_HTTPS_ONLY=true`.
   ```bash
   sudo cp deploy/pharma.service /etc/systemd/system/pharma.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now pharma
   ```

3. **Enable HTTPS with Caddy**:
   ```bash
   sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
   sudo systemctl reload caddy
   ```

4. **Schedule Daily SQLite Backups**:
   ```bash
   sudo crontab -u www-data -e
   ```
   Add:
   ```cron
   30 2 * * * PHARMA_DATA_DIR=/var/lib/pharma /opt/pharma/.venv/bin/python /opt/pharma/scripts/backup_db.py --keep-days 14
   ```
