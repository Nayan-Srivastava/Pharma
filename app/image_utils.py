from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps


ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 25_000_000  # Protect against decompression bombs


def process_pharmacist_photo(raw_bytes: bytes, media_dir: Path, max_bytes: int = 5 * 1024 * 1024) -> str:
    """Validate, auto-orient, resize to <=360px, and save as compact JPEG."""
    if not raw_bytes:
        raise ValueError("Uploaded image is empty.")
    if len(raw_bytes) > max_bytes:
        raise ValueError("Photo is too large. Please upload an image under 5 MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.format not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("Unsupported image format. Please upload a JPG, PNG, or WebP photo.")
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            elif img.mode == "L":
                img = img.convert("RGB")

            img.thumbnail((360, 360), Image.Resampling.LANCZOS)

            media_dir.mkdir(parents=True, exist_ok=True)
            filename = "pharmacist.jpg"
            dest = media_dir / filename
            img.save(dest, format="JPEG", quality=82, optimize=True)
            return filename
    except Image.DecompressionBombError as exc:
        raise ValueError("Image resolution is too large. Please upload a standard photo.") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read the uploaded image. Please choose a valid JPG or PNG file.") from exc
