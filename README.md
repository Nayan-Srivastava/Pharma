# Retail Medical Store Website (Uttar Pradesh)

Mobile-first, server-rendered web portal for a retail medical store in Uttar Pradesh, India.

## Features
- **Public Page (no login)**: Displays pharmacy name, Form 20 & Form 21 licence numbers, licence holder, premises address, registered pharmacist details & photo, click-to-call phone number, `"Stock as of [date]. Please call to confirm availability."`, and a paginated, server-side searchable stock list (`In stock` / `Out of stock` only — no quantities or prices).
- **Mobile-first Responsive UI**: Usable from `320px` width upwards with `44px+` touch targets, `16px` readable inputs, card layout on phones, table layout on tablets/desktops, and zero sideways scrolling.
- **Admin Area (`/admin`)**:
  - Secure login with PBKDF2-SHA256 password hashing, signed `HttpOnly` cookies, CSRF protection, and login rate limiting.
  - Edit store & pharmacist details and upload a pharmacist photo (automatically resized and compressed to a small JPEG).
  - Weekly CSV / Excel (`.xlsx`) upload with one-time remembered column matching, preview before publishing, high out-of-stock warning, and atomic publish (failed uploads keep the previous stock list intact).
  - Manual In-stock / Out-of-stock toggle per medicine.
  - Automatic reminder when stock is older than 6 days.
  - Printable billing counter QR code (`/admin/qr` and `/admin/qr.png`).
- **Privacy**: Purchase price, margin, and supplier columns are never stored or displayed.

---

## Local Setup (Windows / Linux / macOS)

1. **Create a virtual environment and install dependencies**:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux / macOS:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Set an initial admin password** (recommended; otherwise default is `changeme123` with a prompt to change it after login):
   ```bash
   python scripts/set_admin_password.py
   ```

3. **Run the server**:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   Open `http://localhost:8000` for the public page and `http://localhost:8000/admin` for the admin area.

4. **Test with the included sample CSV**:
   Upload `sample_stock.csv` from `/admin/upload`. Notice it includes `Purchase Price`, `Margin %`, and `Supplier` columns — these are automatically ignored and never stored.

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
   Install Caddy (`sudo apt install caddy`), update `deploy/Caddyfile` with your domain name, and reload:
   ```bash
   sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
   sudo systemctl reload caddy
   ```

4. **Schedule Daily SQLite Backups**:
   Add a daily cron job (runs at 2:30 AM IST, keeps 14 days of hot SQLite backups in `/var/lib/pharma/backups`):
   ```bash
   sudo crontab -u www-data -e
   ```
   Add:
   ```cron
   30 2 * * * PHARMA_DATA_DIR=/var/lib/pharma /opt/pharma/.venv/bin/python /opt/pharma/scripts/backup_db.py --keep-days 14
   ```

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `PHARMA_DATA_DIR` | `./data` | Persistent directory for SQLite DB, photos, and backups |
| `PHARMA_SECRET_KEY` | Auto-generated in `PHARMA_DATA_DIR/.secret_key` | Cookie & CSRF signing key |
| `PHARMA_ADMIN_USER` | `admin` | Admin login username |
| `PHARMA_ADMIN_PASSWORD` | `changeme123` (seeded on first run) | Initial admin password |
| `PHARMA_HTTPS_ONLY` | `false` | Set `true` in production behind HTTPS |
| `PHARMA_SITE_URL` | Derived from request URL | Canonical URL encoded in counter QR code |
