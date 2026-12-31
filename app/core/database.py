from __future__ import annotations

import io
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Sequence, Union

import psycopg
from psycopg.rows import dict_row
from PIL import Image, ImageDraw

from app.core.config import Settings
from app.core.security import hash_password
from app.services.i18n_service import transliterate_to_hindi

DbTarget = Union[Path, str, Settings]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _default_pharmacist_photo_bytes(media_dir: Path) -> tuple[str, bytes]:
    media_dir.mkdir(parents=True, exist_ok=True)
    filename = "pharmacist.jpg"
    dest = media_dir / filename
    if dest.exists():
        return filename, dest.read_bytes()

    img = Image.new("RGB", (240, 240), color=(230, 244, 241))
    draw = ImageDraw.Draw(img)
    draw.ellipse((78, 42, 162, 126), fill=(15, 118, 110))
    draw.pieslice((36, 134, 204, 280), start=180, end=360, fill=(15, 118, 110))
    draw.rectangle((108, 168, 132, 212), fill=(255, 255, 255))
    draw.rectangle((98, 182, 142, 198), fill=(255, 255, 255))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85, optimize=True)
    raw = buf.getvalue()
    dest.write_bytes(raw)
    return filename, raw


def _is_postgres_target(target: DbTarget) -> bool:
    if isinstance(target, Settings):
        return bool(target.database_url)
    return isinstance(target, str) and target.startswith(("postgresql://", "postgres://"))


def _resolve_target(target: DbTarget) -> Union[Path, str]:
    if isinstance(target, Settings):
        return target.database_url if target.database_url else target.db_path
    return target


class _PgConnectionWrapper:
    """Thin adapter so `?` parameterized queries run identically on PostgreSQL."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    @staticmethod
    def _translate_sql(sql: str) -> str:
        # Replace SQLite `?` parameter placeholders with psycopg `%s` outside single-quoted literals.
        out: list[str] = []
        in_quote = False
        i = 0
        n = len(sql)
        while i < n:
            ch = sql[i]
            if ch == "'":
                if in_quote and i + 1 < n and sql[i + 1] == "'":
                    out.append("''")
                    i += 2
                    continue
                in_quote = not in_quote
                out.append(ch)
            elif ch == "?" and not in_quote:
                out.append("%s")
            else:
                out.append(ch)
            i += 1
        return "".join(out)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> psycopg.Cursor[Any]:
        pg_sql = self._translate_sql(sql)
        return self._conn.execute(pg_sql, tuple(params))

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def get_sqlite_connection(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection configured with WAL mode and foreign keys."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session(target: DbTarget) -> Iterator[Any]:
    """Transactional database context manager supporting both SQLite and PostgreSQL."""
    resolved = _resolve_target(target)
    if _is_postgres_target(resolved):
        pg_conn = psycopg.connect(str(resolved), row_factory=dict_row, connect_timeout=15)
        wrapper = _PgConnectionWrapper(pg_conn)
        try:
            yield wrapper
            wrapper.commit()
        except Exception:
            wrapper.rollback()
            raise
        finally:
            wrapper.close()
    else:
        conn = get_sqlite_connection(Path(resolved))
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _init_postgres_schema(conn: _PgConnectionWrapper) -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS store_info (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            pharmacy_name TEXT NOT NULL,
            pharmacy_name_hi TEXT NOT NULL DEFAULT '',
            form20_number TEXT NOT NULL,
            form21_number TEXT NOT NULL,
            licence_holder TEXT NOT NULL,
            licence_holder_hi TEXT NOT NULL DEFAULT '',
            licence_holder_address TEXT NOT NULL DEFAULT '',
            licence_holder_address_hi TEXT NOT NULL DEFAULT '',
            premises_address TEXT NOT NULL,
            premises_address_hi TEXT NOT NULL DEFAULT '',
            pharmacist_name TEXT NOT NULL,
            pharmacist_name_hi TEXT NOT NULL DEFAULT '',
            pharmacist_reg_no TEXT NOT NULL,
            pharmacist_photo TEXT NOT NULL DEFAULT '',
            pharmacist_photo_data BYTEA,
            phone TEXT NOT NULL,
            store_timing TEXT NOT NULL DEFAULT '',
            store_timing_hi TEXT NOT NULL DEFAULT '',
            map_url TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_users (
            id SERIAL PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            must_change_password INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS medicines (
            id SERIAL PRIMARY KEY,
            brand_name TEXT NOT NULL,
            generic_name TEXT NOT NULL DEFAULT '',
            manufacturer TEXT NOT NULL DEFAULT '',
            norm_key TEXT UNIQUE NOT NULL,
            is_in_stock INTEGER NOT NULL DEFAULT 1,
            selling_price TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_medicines_brand_lower ON medicines (LOWER(brand_name))",
        "CREATE INDEX IF NOT EXISTS idx_medicines_generic_lower ON medicines (LOWER(generic_name))",
        "CREATE INDEX IF NOT EXISTS idx_medicines_mfg_lower ON medicines (LOWER(manufacturer))",
        "CREATE INDEX IF NOT EXISTS idx_medicines_stock_brand ON medicines (is_in_stock, LOWER(brand_name))",
        """
        CREATE TABLE IF NOT EXISTS stock_uploads (
            id SERIAL PRIMARY KEY,
            uploaded_at TEXT NOT NULL,
            filename TEXT NOT NULL,
            total_rows INTEGER NOT NULL,
            in_stock_count INTEGER NOT NULL,
            out_of_stock_count INTEGER NOT NULL,
            newly_out_of_stock_count INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS column_mappings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            brand_col TEXT NOT NULL,
            generic_col TEXT NOT NULL DEFAULT '',
            manufacturer_col TEXT NOT NULL DEFAULT '',
            quantity_col TEXT NOT NULL,
            price_col TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stock_previews (
            token TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            filename TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )
        """,
    ]
    for stmt in statements:
        conn.execute(stmt)


def _init_sqlite_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS store_info (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            pharmacy_name TEXT NOT NULL,
            pharmacy_name_hi TEXT NOT NULL DEFAULT '',
            form20_number TEXT NOT NULL,
            form21_number TEXT NOT NULL,
            licence_holder TEXT NOT NULL,
            licence_holder_hi TEXT NOT NULL DEFAULT '',
            licence_holder_address TEXT NOT NULL DEFAULT '',
            licence_holder_address_hi TEXT NOT NULL DEFAULT '',
            premises_address TEXT NOT NULL,
            premises_address_hi TEXT NOT NULL DEFAULT '',
            pharmacist_name TEXT NOT NULL,
            pharmacist_name_hi TEXT NOT NULL DEFAULT '',
            pharmacist_reg_no TEXT NOT NULL,
            pharmacist_photo TEXT NOT NULL DEFAULT '',
            pharmacist_photo_data BLOB,
            phone TEXT NOT NULL,
            store_timing TEXT NOT NULL DEFAULT '',
            store_timing_hi TEXT NOT NULL DEFAULT '',
            map_url TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS admin_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            must_change_password INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand_name TEXT NOT NULL,
            generic_name TEXT NOT NULL DEFAULT '',
            manufacturer TEXT NOT NULL DEFAULT '',
            norm_key TEXT UNIQUE NOT NULL,
            is_in_stock INTEGER NOT NULL DEFAULT 1,
            selling_price TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_medicines_brand
            ON medicines(brand_name COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_medicines_generic
            ON medicines(generic_name COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_medicines_manufacturer
            ON medicines(manufacturer COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_medicines_stock
            ON medicines(is_in_stock, brand_name COLLATE NOCASE);

        CREATE TABLE IF NOT EXISTS stock_uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uploaded_at TEXT NOT NULL,
            filename TEXT NOT NULL,
            total_rows INTEGER NOT NULL,
            in_stock_count INTEGER NOT NULL,
            out_of_stock_count INTEGER NOT NULL,
            newly_out_of_stock_count INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS column_mappings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            brand_col TEXT NOT NULL,
            generic_col TEXT NOT NULL DEFAULT '',
            manufacturer_col TEXT NOT NULL DEFAULT '',
            quantity_col TEXT NOT NULL,
            price_col TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS stock_previews (
            token TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            filename TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        """
    )

    med_cols = {row["name"] for row in conn.execute("PRAGMA table_info(medicines)").fetchall()}
    if "selling_price" not in med_cols:
        conn.execute("ALTER TABLE medicines ADD COLUMN selling_price TEXT NOT NULL DEFAULT ''")

    map_cols = {row["name"] for row in conn.execute("PRAGMA table_info(column_mappings)").fetchall()}
    if "price_col" not in map_cols:
        conn.execute("ALTER TABLE column_mappings ADD COLUMN price_col TEXT NOT NULL DEFAULT ''")

    store_cols = {row["name"] for row in conn.execute("PRAGMA table_info(store_info)").fetchall()}
    for col_name in (
        "licence_holder_address",
        "pharmacy_name_hi",
        "licence_holder_hi",
        "licence_holder_address_hi",
        "premises_address_hi",
        "pharmacist_name_hi",
        "store_timing",
        "store_timing_hi",
        "map_url",
    ):
        if col_name not in store_cols:
            conn.execute(f"ALTER TABLE store_info ADD COLUMN {col_name} TEXT NOT NULL DEFAULT ''")
    if "pharmacist_photo_data" not in store_cols:
        conn.execute("ALTER TABLE store_info ADD COLUMN pharmacist_photo_data BLOB")

    admin_cols = {row["name"] for row in conn.execute("PRAGMA table_info(admin_users)").fetchall()}
    if "role" not in admin_cols:
        conn.execute("ALTER TABLE admin_users ADD COLUMN role TEXT NOT NULL DEFAULT 'admin'")


def init_db(settings: Settings) -> None:
    """Initialize schema, run idempotent migrations, and seed initial data on SQLite or PostgreSQL."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)

    is_pg = _is_postgres_target(settings)
    with db_session(settings) as conn:
        if is_pg:
            _init_postgres_schema(conn)
        else:
            _init_sqlite_schema(conn)

        existing_store = conn.execute("SELECT * FROM store_info WHERE id = 1").fetchone()
        if not existing_store:
            default_photo, default_photo_bytes = _default_pharmacist_photo_bytes(settings.media_dir)
            conn.execute(
                """
                INSERT INTO store_info (
                    id, pharmacy_name, pharmacy_name_hi, form20_number, form21_number,
                    licence_holder, licence_holder_hi, licence_holder_address, licence_holder_address_hi,
                    premises_address, premises_address_hi, pharmacist_name, pharmacist_name_hi,
                    pharmacist_reg_no, pharmacist_photo, pharmacist_photo_data, phone, store_timing, store_timing_hi, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Gomti Nagar Medical Store",
                    "गोमती नगर मेडिकल स्टोर",
                    "UP-LKO-20-2024-041892",
                    "UP-LKO-21-2024-041893",
                    "Rajesh Kumar Verma",
                    "राजेश कुमार वर्मा",
                    "4/218, Vivek Khand, Gomti Nagar, Lucknow, Uttar Pradesh - 226010",
                    "4/218, विवेक खंड, गोमती नगर, लखनऊ, उत्तर प्रदेश - 226010",
                    "Shop No. 14, Ground Floor, Patrakar Puram, Gomti Nagar, Lucknow, Uttar Pradesh - 226010",
                    "दुकान नं. 14, ग्राउंड फ्लोर, पत्रकार पुरम, गोमती नगर, लखनऊ, उत्तर प्रदेश - 226010",
                    "Ankit Sharma",
                    "अंकित शर्मा",
                    "UPPC-78452",
                    default_photo,
                    default_photo_bytes,
                    "+91-9839012345",
                    "Mon–Sun: 9:00 AM – 10:00 PM",
                    "सोम–रवि: सुबह 9:00 – रात 10:00 बजे",
                    utc_now_iso(),
                ),
            )
        else:
            needs_default_photo = not existing_store["pharmacist_photo"] or existing_store["pharmacist_photo_data"] is None
            if needs_default_photo:
                default_photo, default_photo_bytes = _default_pharmacist_photo_bytes(settings.media_dir)
            else:
                default_photo, default_photo_bytes = existing_store["pharmacist_photo"], existing_store["pharmacist_photo_data"]

            conn.execute(
                """
                UPDATE store_info SET
                    pharmacy_name = CASE WHEN pharmacy_name = 'Your Pharmacy Name (as on licence)' THEN 'Gomti Nagar Medical Store' ELSE pharmacy_name END,
                    form20_number = CASE WHEN form20_number IN ('UP-XX-20-XXXXXX', 'Enter Form 20 licence number (as on licence)') THEN 'UP-LKO-20-2024-041892' ELSE form20_number END,
                    form21_number = CASE WHEN form21_number IN ('UP-XX-21-XXXXXX', 'Enter Form 21 licence number (as on licence)') THEN 'UP-LKO-21-2024-041893' ELSE form21_number END,
                    licence_holder = CASE WHEN licence_holder = 'Licence Holder Name' THEN 'Rajesh Kumar Verma' ELSE licence_holder END,
                    licence_holder_address = CASE WHEN licence_holder_address = '' THEN '4/218, Vivek Khand, Gomti Nagar, Lucknow, Uttar Pradesh - 226010' ELSE licence_holder_address END,
                    premises_address = CASE WHEN premises_address = 'Shop No. 1, Main Market, Uttar Pradesh - 226001' THEN 'Shop No. 14, Ground Floor, Patrakar Puram, Gomti Nagar, Lucknow, Uttar Pradesh - 226010' ELSE premises_address END,
                    pharmacist_name = CASE WHEN pharmacist_name = 'Registered Pharmacist Name' THEN 'Ankit Sharma' ELSE pharmacist_name END,
                    pharmacist_reg_no = CASE WHEN pharmacist_reg_no IN ('UPPC-XXXXXX', 'Enter UPPC registration number') THEN 'UPPC-78452' ELSE pharmacist_reg_no END,
                    pharmacist_photo = CASE WHEN pharmacist_photo = '' THEN ? ELSE pharmacist_photo END,
                    pharmacist_photo_data = CASE WHEN pharmacist_photo_data IS NULL AND pharmacist_photo != '' THEN ? ELSE pharmacist_photo_data END,
                    phone = CASE WHEN phone = '+91-9876543210' THEN '+91-9839012345' ELSE phone END,
                    store_timing = CASE WHEN store_timing = '' THEN 'Mon–Sun: 9:00 AM – 10:00 PM' ELSE store_timing END,
                    store_timing_hi = CASE WHEN store_timing_hi = '' THEN 'सोम–रवि: सुबह 9:00 – रात 10:00 बजे' ELSE store_timing_hi END
                WHERE id = 1
                """,
                (default_photo, default_photo_bytes),
            )
            refreshed = conn.execute("SELECT * FROM store_info WHERE id = 1").fetchone()
            if refreshed:
                conn.execute(
                    """
                    UPDATE store_info SET
                        pharmacy_name_hi = CASE WHEN pharmacy_name_hi = '' THEN ? ELSE pharmacy_name_hi END,
                        licence_holder_hi = CASE WHEN licence_holder_hi = '' THEN ? ELSE licence_holder_hi END,
                        licence_holder_address_hi = CASE WHEN licence_holder_address_hi = '' THEN ? ELSE licence_holder_address_hi END,
                        premises_address_hi = CASE WHEN premises_address_hi = '' THEN ? ELSE premises_address_hi END,
                        pharmacist_name_hi = CASE WHEN pharmacist_name_hi = '' THEN ? ELSE pharmacist_name_hi END
                    WHERE id = 1
                    """,
                    (
                        transliterate_to_hindi(refreshed["pharmacy_name"]),
                        transliterate_to_hindi(refreshed["licence_holder"]),
                        transliterate_to_hindi(refreshed["licence_holder_address"]),
                        transliterate_to_hindi(refreshed["premises_address"]),
                        transliterate_to_hindi(refreshed["pharmacist_name"]),
                    ),
                )

        existing_admin = conn.execute(
            "SELECT id FROM admin_users WHERE username = ?",
            (settings.admin_user,),
        ).fetchone()
        if not existing_admin:
            initial_pw = settings.admin_initial_password or "changeme123"
            must_change = 0 if settings.admin_initial_password else 1
            conn.execute(
                """
                INSERT INTO admin_users (username, password_hash, role, must_change_password, updated_at)
                VALUES (?, ?, 'admin', ?, ?)
                """,
                (settings.admin_user, hash_password(initial_pw), must_change, utc_now_iso()),
            )
