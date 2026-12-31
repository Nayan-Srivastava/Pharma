from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageOps

from app.core.database import db_session, utc_now_iso
from app.services.i18n_service import transliterate_to_hindi

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 25_000_000  # Protect against decompression bombs


class StoreValidationError(ValueError):
    """Raised when store details or photo upload validation fails."""


def process_pharmacist_photo(
    raw_bytes: bytes,
    media_dir: Path,
    max_bytes: int = 5 * 1024 * 1024,
) -> tuple[str, bytes]:
    """Validate, auto-orient, resize to <=360px, save as compact JPEG, and return (filename, bytes)."""
    if not raw_bytes:
        raise StoreValidationError("Uploaded image is empty.")
    if len(raw_bytes) > max_bytes:
        raise StoreValidationError("Photo is too large. Please upload an image under 5 MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.format not in ALLOWED_IMAGE_FORMATS:
                raise StoreValidationError("Unsupported image format. Please upload a JPG, PNG, or WebP photo.")
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            elif img.mode == "L":
                img = img.convert("RGB")

            img.thumbnail((360, 360), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82, optimize=True)
            jpeg_bytes = buf.getvalue()

            media_dir.mkdir(parents=True, exist_ok=True)
            filename = "pharmacist.jpg"
            (media_dir / filename).write_bytes(jpeg_bytes)
            return filename, jpeg_bytes
    except Image.DecompressionBombError as exc:
        raise StoreValidationError("Image resolution is too large. Please upload a standard photo.") from exc
    except StoreValidationError:
        raise
    except Exception as exc:
        raise StoreValidationError("Could not read the uploaded image. Please choose a valid JPG or PNG file.") from exc


def validate_store_fields(
    *,
    pharmacy_name: str,
    form20_number: str,
    form21_number: str,
    licence_holder: str,
    licence_holder_address: str,
    premises_address: str,
    pharmacist_name: str,
    pharmacist_reg_no: str,
    phone: str,
    map_url: str,
) -> str:
    """Validate required store text fields and optional map URL; return cleaned map_url."""
    required_fields = [
        ("Pharmacy name", pharmacy_name),
        ("Form 20 licence number", form20_number),
        ("Form 21 licence number", form21_number),
        ("Licence holder name", licence_holder),
        ("Licence holder address", licence_holder_address),
        ("Premises address", premises_address),
        ("Pharmacist name", pharmacist_name),
        ("Registration number", pharmacist_reg_no),
        ("Phone number", phone),
    ]
    for label, val in required_fields:
        cleaned = val.strip()
        if not cleaned or len(cleaned) > 400:
            raise StoreValidationError(f"{label} must be between 1 and 400 characters.")

    clean_map_url = map_url.strip()
    if clean_map_url:
        if len(clean_map_url) > 500 or not (
            clean_map_url.startswith("https://") or clean_map_url.startswith("http://")
        ):
            raise StoreValidationError("Map location URL must start with https:// or http:// (max 500 characters).")
    return clean_map_url


def get_store_info(db_path: Any) -> dict[str, Any]:
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, pharmacy_name, pharmacy_name_hi, form20_number, form21_number,
                   licence_holder, licence_holder_hi, licence_holder_address, licence_holder_address_hi,
                   premises_address, premises_address_hi, pharmacist_name, pharmacist_name_hi,
                   pharmacist_reg_no, pharmacist_photo, phone, store_timing, store_timing_hi,
                   map_url, updated_at
            FROM store_info WHERE id = 1
            """
        ).fetchone()
        return dict(row) if row else {}


def get_pharmacist_photo_bytes(db_path: Any, filename: str) -> Optional[bytes]:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT pharmacist_photo, pharmacist_photo_data FROM store_info WHERE id = 1"
        ).fetchone()
        if not row or row["pharmacist_photo"] != filename or not row["pharmacist_photo_data"]:
            return None
        return bytes(row["pharmacist_photo_data"])


def update_store_info(
    db_path: Any,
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
    store_timing: str = "",
    store_timing_hi: str = "",
    map_url: str = "",
    pharmacist_photo: Optional[str] = None,
    pharmacist_photo_data: Optional[bytes] = None,
) -> None:
    """Persist store details, auto-filling any blank Hindi fields via transliteration."""
    resolved_pharmacy_hi = pharmacy_name_hi.strip() or transliterate_to_hindi(pharmacy_name)
    resolved_holder_hi = licence_holder_hi.strip() or transliterate_to_hindi(licence_holder)
    resolved_holder_addr_hi = licence_holder_address_hi.strip() or transliterate_to_hindi(licence_holder_address)
    resolved_premises_hi = premises_address_hi.strip() or transliterate_to_hindi(premises_address)
    resolved_pharmacist_hi = pharmacist_name_hi.strip() or transliterate_to_hindi(pharmacist_name)
    resolved_timing_hi = store_timing_hi.strip() or transliterate_to_hindi(store_timing)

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
                    pharmacist_reg_no = ?, pharmacist_photo = ?, pharmacist_photo_data = ?, phone = ?,
                    store_timing = ?, store_timing_hi = ?, map_url = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    pharmacy_name.strip(),
                    resolved_pharmacy_hi,
                    form20_number.strip(),
                    form21_number.strip(),
                    licence_holder.strip(),
                    resolved_holder_hi,
                    licence_holder_address.strip(),
                    resolved_holder_addr_hi,
                    premises_address.strip(),
                    resolved_premises_hi,
                    pharmacist_name.strip(),
                    resolved_pharmacist_hi,
                    pharmacist_reg_no.strip(),
                    pharmacist_photo,
                    pharmacist_photo_data,
                    phone.strip(),
                    store_timing.strip()[:200],
                    resolved_timing_hi[:200],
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
                    pharmacist_reg_no = ?, phone = ?,
                    store_timing = ?, store_timing_hi = ?, map_url = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    pharmacy_name.strip(),
                    resolved_pharmacy_hi,
                    form20_number.strip(),
                    form21_number.strip(),
                    licence_holder.strip(),
                    resolved_holder_hi,
                    licence_holder_address.strip(),
                    resolved_holder_addr_hi,
                    premises_address.strip(),
                    resolved_premises_hi,
                    pharmacist_name.strip(),
                    resolved_pharmacist_hi,
                    pharmacist_reg_no.strip(),
                    phone.strip(),
                    store_timing.strip()[:200],
                    resolved_timing_hi[:200],
                    map_url.strip(),
                    utc_now_iso(),
                ),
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
