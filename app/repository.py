from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.db import db_session, utc_now_iso


def get_store_info(db_path: Path) -> dict[str, Any]:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM store_info WHERE id = 1").fetchone()
        return dict(row) if row else {}


def update_store_info(
    db_path: Path,
    *,
    pharmacy_name: str,
    pharmacy_name_hi: str = "",
    form20_number: str,
    form21_number: str,
    licence_holder: str,
    licence_holder_hi: str = "",
    licence_holder_address: str,
    licence_holder_address_hi: str = "",
    premises_address: str,
    premises_address_hi: str = "",
    pharmacist_name: str,
    pharmacist_name_hi: str = "",
    pharmacist_reg_no: str,
    phone: str,
    map_url: str = "",
    pharmacist_photo: Optional[str] = None,
) -> None:
    with db_session(db_path) as conn:
        if pharmacist_photo is not None:
            conn.execute(
                """
                UPDATE store_info SET
                    pharmacy_name = ?, pharmacy_name_hi = ?, form20_number = ?, form21_number = ?,
                    licence_holder = ?, licence_holder_hi = ?,
                    licence_holder_address = ?, licence_holder_address_hi = ?,
                    premises_address = ?, premises_address_hi = ?,
                    pharmacist_name = ?, pharmacist_name_hi = ?,
                    pharmacist_reg_no = ?, pharmacist_photo = ?, phone = ?, map_url = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    pharmacy_name.strip(),
                    pharmacy_name_hi.strip(),
                    form20_number.strip(),
                    form21_number.strip(),
                    licence_holder.strip(),
                    licence_holder_hi.strip(),
                    licence_holder_address.strip(),
                    licence_holder_address_hi.strip(),
                    premises_address.strip(),
                    premises_address_hi.strip(),
                    pharmacist_name.strip(),
                    pharmacist_name_hi.strip(),
                    pharmacist_reg_no.strip(),
                    pharmacist_photo,
                    phone.strip(),
                    map_url.strip(),
                    utc_now_iso(),
                ),
            )
        else:
            conn.execute(
                """
                UPDATE store_info SET
                    pharmacy_name = ?, pharmacy_name_hi = ?, form20_number = ?, form21_number = ?,
                    licence_holder = ?, licence_holder_hi = ?,
                    licence_holder_address = ?, licence_holder_address_hi = ?,
                    premises_address = ?, premises_address_hi = ?,
                    pharmacist_name = ?, pharmacist_name_hi = ?,
                    pharmacist_reg_no = ?, phone = ?, map_url = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    pharmacy_name.strip(),
                    pharmacy_name_hi.strip(),
                    form20_number.strip(),
                    form21_number.strip(),
                    licence_holder.strip(),
                    licence_holder_hi.strip(),
                    licence_holder_address.strip(),
                    licence_holder_address_hi.strip(),
                    premises_address.strip(),
                    premises_address_hi.strip(),
                    pharmacist_name.strip(),
                    pharmacist_name_hi.strip(),
                    pharmacist_reg_no.strip(),
                    phone.strip(),
                    map_url.strip(),
                    utc_now_iso(),
                ),
            )


def get_last_upload(db_path: Path) -> Optional[dict[str, Any]]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM stock_uploads ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def get_stock_age_days(last_upload: Optional[dict[str, Any]]) -> Optional[int]:
    if not last_upload or not last_upload.get("uploaded_at"):
        return None
    try:
        dt = datetime.fromisoformat(last_upload["uploaded_at"])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        return max(0, delta.days)
    except ValueError:
        return None


def search_medicines(
    db_path: Path,
    *,
    query: str = "",
    status_filter: str = "all",
    page: int = 1,
    per_page: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    page = max(1, page)
    offset = (page - 1) * per_page

    where_clauses: list[str] = []
    params: list[Any] = []

    q = query.strip()
    if q:
        like = f"%{q}%"
        where_clauses.append(
            "(brand_name LIKE ? COLLATE NOCASE OR generic_name LIKE ? COLLATE NOCASE OR manufacturer LIKE ? COLLATE NOCASE)"
        )
        params.extend([like, like, like])

    if status_filter == "in":
        where_clauses.append("is_in_stock = 1")
    elif status_filter == "out":
        where_clauses.append("is_in_stock = 0")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    with db_session(db_path) as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM medicines {where_sql}",
            params,
        ).fetchone()
        total = int(total_row["cnt"]) if total_row else 0

        rows = conn.execute(
            f"""
            SELECT id, brand_name, generic_name, manufacturer, is_in_stock, selling_price, updated_at
            FROM medicines
            {where_sql}
            ORDER BY is_in_stock DESC, brand_name COLLATE NOCASE ASC
            LIMIT ? OFFSET ?
            """,
            [*params, per_page, offset],
        ).fetchall()
        return [dict(r) for r in rows], total


def get_stock_counts(db_path: Path) -> dict[str, int]:
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN is_in_stock = 1 THEN 1 ELSE 0 END), 0) AS in_stock,
                COALESCE(SUM(CASE WHEN is_in_stock = 0 THEN 1 ELSE 0 END), 0) AS out_of_stock
            FROM medicines
            """
        ).fetchone()
        return dict(row) if row else {"total": 0, "in_stock": 0, "out_of_stock": 0}


def toggle_medicine_stock(db_path: Path, medicine_id: int) -> Optional[bool]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT is_in_stock FROM medicines WHERE id = ?",
            (medicine_id,),
        ).fetchone()
        if not row:
            return None
        new_val = 0 if row["is_in_stock"] == 1 else 1
        conn.execute(
            "UPDATE medicines SET is_in_stock = ?, updated_at = ? WHERE id = ?",
            (new_val, utc_now_iso(), medicine_id),
        )
        return bool(new_val)


def update_medicine_price(db_path: Path, medicine_id: int, selling_price: str) -> bool:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "UPDATE medicines SET selling_price = ?, updated_at = ? WHERE id = ?",
            (selling_price, utc_now_iso(), medicine_id),
        )
        return cur.rowcount > 0


def get_column_mapping(db_path: Path) -> Optional[dict[str, str]]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT brand_col, generic_col, manufacturer_col, quantity_col, price_col FROM column_mappings WHERE id = 1"
        ).fetchone()
        return dict(row) if row else None


def save_column_mapping(
    db_path: Path,
    *,
    brand_col: str,
    generic_col: str,
    manufacturer_col: str,
    quantity_col: str,
    price_col: str = "",
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO column_mappings (id, brand_col, generic_col, manufacturer_col, quantity_col, price_col, updated_at)
            VALUES (1, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                brand_col = excluded.brand_col,
                generic_col = excluded.generic_col,
                manufacturer_col = excluded.manufacturer_col,
                quantity_col = excluded.quantity_col,
                price_col = excluded.price_col,
                updated_at = excluded.updated_at
            """,
            (brand_col, generic_col, manufacturer_col, quantity_col, price_col, utc_now_iso()),
        )


def get_admin_user(db_path: Path, username: str) -> Optional[dict[str, Any]]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM admin_users WHERE username = ?",
            (username,),
        ).fetchone()
        return dict(row) if row else None


def update_admin_password(db_path: Path, username: str, new_password_hash: str) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE admin_users SET password_hash = ?, must_change_password = 0, updated_at = ? WHERE username = ?",
            (new_password_hash, utc_now_iso(), username),
        )
