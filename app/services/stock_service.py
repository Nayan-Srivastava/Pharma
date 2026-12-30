from __future__ import annotations

import csv
import io
import json
import math
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from openpyxl import load_workbook

from app.core.database import db_session, utc_now_iso

MAX_STOCK_ROWS = 50_000
PREVIEW_TTL_HOURS = 2

SENSITIVE_COLUMN_PATTERNS = re.compile(
    r"(purchase|cost|buy|margin|profit|markup|supplier|vendor|distributor|wholesaler|stockist|pts|ptr|discount|gst|tax)",
    re.IGNORECASE,
)


class StockImportError(Exception):
    """Raised when an uploaded stock file cannot be parsed or validated."""


def collapse_ws(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def make_norm_key(brand: str, generic: str, manufacturer: str) -> str:
    return f"{collapse_ws(brand).lower()}|{collapse_ws(generic).lower()}|{collapse_ws(manufacturer).lower()}"


def parse_is_in_stock(raw_value: Any) -> bool:
    if raw_value is None:
        return False
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, (int, float)):
        return float(raw_value) > 0

    text = collapse_ws(raw_value).lower()
    if not text:
        return False
    if text in {"out of stock", "out", "no", "n", "false", "nil", "none", "unavailable", "0"}:
        return False
    if text in {"in stock", "instock", "yes", "y", "true", "available", "ok"}:
        return True

    cleaned = text.replace(",", "")
    try:
        return float(cleaned) > 0
    except ValueError as exc:
        raise StockImportError(
            f"Could not understand stock quantity/status value '{raw_value}'. "
            "Use numbers (e.g. 10, 0) or 'In stock' / 'Out of stock'."
        ) from exc


def format_selling_price(raw_value: Any) -> str:
    text = collapse_ws(raw_value)
    if not text:
        return ""
    cleaned = text.replace("₹", "").replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
    try:
        num = float(cleaned)
        if num <= 0:
            return ""
        return f"₹{num:.2f}"
    except ValueError:
        return text[:32]


def parse_spreadsheet_bytes(filename: str, raw_bytes: bytes) -> tuple[list[str], list[dict[str, str]]]:
    if not raw_bytes:
        raise StockImportError("The uploaded file is empty.")

    lower_name = (filename or "").lower()
    if lower_name.endswith(".csv"):
        return _parse_csv(raw_bytes)
    if lower_name.endswith(".xlsx"):
        return _parse_xlsx(raw_bytes)
    if lower_name.endswith(".xls"):
        raise StockImportError(
            "Legacy .xls format is not supported. Please save the file as .xlsx or .csv and upload again."
        )
    raise StockImportError("Unsupported file type. Please upload a .csv or .xlsx file.")


def _parse_csv(raw_bytes: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise StockImportError("Could not decode CSV text. Please save as UTF-8 CSV.")

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.reader(io.StringIO(text), dialect=dialect)
    rows = list(reader)
    if not rows:
        raise StockImportError("The CSV file has no rows.")

    raw_headers = [collapse_ws(h) for h in rows[0]]
    headers = [h if h else f"Column {idx + 1}" for idx, h in enumerate(raw_headers)]
    if not any(raw_headers):
        raise StockImportError("The CSV file is missing a header row.")

    records: list[dict[str, str]] = []
    for row in rows[1:]:
        if not any(collapse_ws(cell) for cell in row):
            continue
        if len(records) >= MAX_STOCK_ROWS:
            raise StockImportError(f"File exceeds maximum supported limit of {MAX_STOCK_ROWS} rows.")
        record: dict[str, str] = {}
        for idx, header in enumerate(headers):
            record[header] = collapse_ws(row[idx]) if idx < len(row) else ""
        records.append(record)

    if not records:
        raise StockImportError("The CSV file contains headers but no medicine rows.")
    return headers, records


def _parse_xlsx(raw_bytes: bytes) -> tuple[list[str], list[dict[str, str]]]:
    try:
        wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise StockImportError("Could not open Excel file. Please ensure it is a valid .xlsx workbook.") from exc

    try:
        ws = wb.active
        row_iter = ws.iter_rows(values_only=True)
        try:
            first_row = next(row_iter)
        except StopIteration as exc:
            raise StockImportError("The Excel sheet is empty.") from exc

        raw_headers = [collapse_ws(h) for h in first_row]
        while raw_headers and not raw_headers[-1]:
            raw_headers.pop()
        if not raw_headers or not any(raw_headers):
            raise StockImportError("The Excel sheet is missing a header row.")

        headers = [h if h else f"Column {idx + 1}" for idx, h in enumerate(raw_headers)]
        records: list[dict[str, str]] = []
        for row in row_iter:
            sliced = row[: len(headers)]
            if not any(collapse_ws(cell) for cell in sliced):
                continue
            if len(records) >= MAX_STOCK_ROWS:
                raise StockImportError(f"Sheet exceeds maximum supported limit of {MAX_STOCK_ROWS} rows.")
            record: dict[str, str] = {}
            for idx, header in enumerate(headers):
                val = sliced[idx] if idx < len(sliced) else ""
                record[header] = collapse_ws(val)
            records.append(record)

        if not records:
            raise StockImportError("The Excel sheet contains headers but no medicine rows.")
        return headers, records
    finally:
        wb.close()


def suggest_column_mapping(headers: list[str]) -> dict[str, str]:
    """Guess likely column names for first-time uploads."""
    lower_map = {h.lower(): h for h in headers}

    def find_match(keywords: tuple[str, ...]) -> str:
        for kw in keywords:
            for low, orig in lower_map.items():
                if low == kw:
                    return orig
        for kw in keywords:
            for low, orig in lower_map.items():
                if kw in low and not SENSITIVE_COLUMN_PATTERNS.search(low):
                    return orig
        return ""

    return {
        "brand_col": find_match(("brand name", "brand", "medicine name", "medicine", "item name", "item", "product")),
        "generic_col": find_match(("generic name", "generic", "composition", "salt", "molecule")),
        "manufacturer_col": find_match(("manufacturer", "company", "mfg", "mfr", "make")),
        "quantity_col": find_match(("quantity", "qty", "stock", "closing stock", "balance", "avail", "status")),
        "price_col": find_match(("selling price", "mrp", "ptc", "retail price", "sale price", "price")),
    }


def is_sensitive_header(header: str) -> bool:
    return bool(SENSITIVE_COLUMN_PATTERNS.search(header or ""))


@dataclass
class PreviewResult:
    token: str
    filename: str
    total_uploaded: int
    new_in_stock: int
    new_out_of_stock: int
    restocked: int
    became_out_of_stock: int
    missing_became_out: int
    unchanged: int
    warn_high_out_of_stock: bool
    warning_message: str
    changes_sample: list[dict[str, Any]]


def build_sanitized_preview(
    db_path: Path,
    filename: str,
    records: list[dict[str, str]],
    brand_col: str,
    generic_col: str,
    manufacturer_col: str,
    quantity_col: str,
    price_col: str = "",
) -> PreviewResult:
    """Extract ONLY brand, generic, manufacturer, selling price, and boolean in_stock; compute diff and store preview."""
    if not brand_col or not quantity_col:
        raise StockImportError("Brand Name and Quantity/Stock columns are required.")

    uploaded_map: dict[str, dict[str, Any]] = {}
    for idx, row in enumerate(records, start=2):
        if brand_col not in row or quantity_col not in row:
            raise StockImportError("Selected columns were not found in the uploaded file.")
        brand = collapse_ws(row.get(brand_col, ""))
        if not brand:
            continue
        generic = collapse_ws(row.get(generic_col, "")) if generic_col else ""
        manufacturer = collapse_ws(row.get(manufacturer_col, "")) if manufacturer_col else ""
        selling_price = format_selling_price(row.get(price_col, "")) if price_col else ""
        try:
            in_stock = parse_is_in_stock(row.get(quantity_col))
        except StockImportError as exc:
            raise StockImportError(f"Row {idx} ({brand}): {exc}") from exc

        key = make_norm_key(brand, generic, manufacturer)
        if key in uploaded_map:
            if in_stock:
                uploaded_map[key]["is_in_stock"] = True
            if selling_price and not uploaded_map[key].get("selling_price"):
                uploaded_map[key]["selling_price"] = selling_price
        else:
            uploaded_map[key] = {
                "brand_name": brand,
                "generic_name": generic,
                "manufacturer": manufacturer,
                "norm_key": key,
                "is_in_stock": in_stock,
                "selling_price": selling_price,
            }

    if not uploaded_map:
        raise StockImportError("No valid medicine rows found (all Brand Name cells were empty).")

    with db_session(db_path) as conn:
        existing_rows = conn.execute(
            "SELECT id, brand_name, generic_name, manufacturer, norm_key, is_in_stock FROM medicines"
        ).fetchall()

        existing_by_key = {row["norm_key"]: dict(row) for row in existing_rows}
        current_in_stock_count = sum(1 for row in existing_rows if row["is_in_stock"] == 1)

        new_in_stock = 0
        new_out_of_stock = 0
        restocked = 0
        became_out_of_stock = 0
        missing_became_out = 0
        unchanged = 0
        changes: list[dict[str, Any]] = []

        for key, item in uploaded_map.items():
            prev = existing_by_key.get(key)
            if prev is None:
                if item["is_in_stock"]:
                    new_in_stock += 1
                    change_label = "New (In stock)"
                else:
                    new_out_of_stock += 1
                    change_label = "New (Out of stock)"
                changes.append({**item, "change": change_label})
            else:
                was_in = bool(prev["is_in_stock"])
                now_in = bool(item["is_in_stock"])
                if not was_in and now_in:
                    restocked += 1
                    changes.append({**item, "change": "Now In stock"})
                elif was_in and not now_in:
                    became_out_of_stock += 1
                    changes.append({**item, "change": "Now Out of stock (qty 0)"})
                else:
                    unchanged += 1

        missing_keys: list[str] = []
        for key, prev in existing_by_key.items():
            if key not in uploaded_map and prev["is_in_stock"] == 1:
                became_out_of_stock += 1
                missing_became_out += 1
                missing_keys.append(key)
                changes.append(
                    {
                        "brand_name": prev["brand_name"],
                        "generic_name": prev["generic_name"],
                        "manufacturer": prev["manufacturer"],
                        "norm_key": key,
                        "is_in_stock": False,
                        "selling_price": "",
                        "change": "Missing from file → Out of stock",
                    }
                )

        warn_high = False
        warning_msg = ""
        if current_in_stock_count > 0 and became_out_of_stock > 0:
            threshold = max(5, int(current_in_stock_count * 0.30))
            if became_out_of_stock >= threshold or became_out_of_stock >= 25:
                warn_high = True
                pct = round((became_out_of_stock / current_in_stock_count) * 100)
                warning_msg = (
                    f"Warning: {became_out_of_stock} currently in-stock item(s) ({pct}% of your stock) "
                    f"will become Out of stock (including {missing_became_out} missing from this file). "
                    "Please double-check that you uploaded the complete stock list."
                )

        token = secrets.token_urlsafe(24)
        payload = {
            "items": list(uploaded_map.values()),
            "missing_keys": missing_keys,
            "summary": {
                "total_uploaded": len(uploaded_map),
                "new_in_stock": new_in_stock,
                "new_out_of_stock": new_out_of_stock,
                "restocked": restocked,
                "became_out_of_stock": became_out_of_stock,
                "missing_became_out": missing_became_out,
                "unchanged": unchanged,
                "warn_high_out_of_stock": warn_high,
                "warning_message": warning_msg,
            },
            "changes_sample": changes[:100],
        }

        cutoff = (datetime.now(timezone.utc) - timedelta(hours=PREVIEW_TTL_HOURS)).replace(microsecond=0).isoformat()
        conn.execute("DELETE FROM stock_previews WHERE created_at < ?", (cutoff,))

        conn.execute(
            """
            INSERT INTO stock_previews (token, created_at, filename, payload_json)
            VALUES (?, ?, ?, ?)
            """,
            (token, utc_now_iso(), filename, json.dumps(payload)),
        )

        return PreviewResult(
            token=token,
            filename=filename,
            total_uploaded=len(uploaded_map),
            new_in_stock=new_in_stock,
            new_out_of_stock=new_out_of_stock,
            restocked=restocked,
            became_out_of_stock=became_out_of_stock,
            missing_became_out=missing_became_out,
            unchanged=unchanged,
            warn_high_out_of_stock=warn_high,
            warning_message=warning_msg,
            changes_sample=changes[:100],
        )


def get_preview(db_path: Path, token: str) -> Optional[dict[str, Any]]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT filename, payload_json FROM stock_previews WHERE token = ?",
            (token,),
        ).fetchone()
    if not row:
        return None
    payload = json.loads(row["payload_json"])
    return {"filename": row["filename"], "payload": payload}


def delete_preview(db_path: Path, token: str) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM stock_previews WHERE token = ?", (token,))


def publish_preview(db_path: Path, token: str) -> dict[str, Any]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT filename, payload_json FROM stock_previews WHERE token = ?",
            (token,),
        ).fetchone()
        if not row:
            raise StockImportError("Preview expired or not found. Please upload the stock file again.")

        payload = json.loads(row["payload_json"])
        now = utc_now_iso()

        conn.execute("UPDATE medicines SET is_in_stock = 0, updated_at = ?", (now,))

        in_stock_count = 0
        out_of_stock_count = 0
        for item in payload["items"]:
            is_in = 1 if item["is_in_stock"] else 0
            if is_in:
                in_stock_count += 1
            else:
                out_of_stock_count += 1

            conn.execute(
                """
                INSERT INTO medicines (brand_name, generic_name, manufacturer, norm_key, is_in_stock, selling_price, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(norm_key) DO UPDATE SET
                    brand_name = excluded.brand_name,
                    generic_name = excluded.generic_name,
                    manufacturer = excluded.manufacturer,
                    is_in_stock = excluded.is_in_stock,
                    selling_price = excluded.selling_price,
                    updated_at = excluded.updated_at
                """,
                (
                    item["brand_name"],
                    item["generic_name"],
                    item["manufacturer"],
                    item["norm_key"],
                    is_in,
                    item.get("selling_price", ""),
                    now,
                ),
            )

        summary = payload["summary"]
        conn.execute(
            """
            INSERT INTO stock_uploads (
                uploaded_at, filename, total_rows, in_stock_count, out_of_stock_count, newly_out_of_stock_count
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                row["filename"],
                summary["total_uploaded"],
                in_stock_count,
                out_of_stock_count,
                summary["became_out_of_stock"],
            ),
        )

        conn.execute("DELETE FROM stock_previews WHERE token = ?", (token,))
        return summary


def get_last_upload(db_path: Path) -> Optional[dict[str, Any]]:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM stock_uploads ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None


def get_upload_history(db_path: Path, limit: int = 12) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, uploaded_at, total_rows, in_stock_count, out_of_stock_count
            FROM stock_uploads
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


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
) -> tuple[list[dict[str, Any]], int, int, int]:
    """Return (medicines, total_count, clamped_page, total_pages)."""
    page = max(1, page)

    where_clauses: list[str] = []
    params: list[Any] = []

    q = query.strip()
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        where_clauses.append(
            "(brand_name LIKE ? ESCAPE '\\' COLLATE NOCASE "
            "OR generic_name LIKE ? ESCAPE '\\' COLLATE NOCASE "
            "OR manufacturer LIKE ? ESCAPE '\\' COLLATE NOCASE)"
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
        total_pages = max(1, math.ceil(total / per_page))
        clamped_page = min(page, total_pages)
        offset = (clamped_page - 1) * per_page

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
        return [dict(r) for r in rows], total, clamped_page, total_pages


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
        row = conn.execute("SELECT is_in_stock FROM medicines WHERE id = ?", (medicine_id,)).fetchone()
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
