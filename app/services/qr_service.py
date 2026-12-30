from __future__ import annotations

import io
import segno


def generate_qr_svg(url: str) -> str:
    """Generate an inline SVG QR code for the given URL."""
    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=6, border=2, xmldecl=False)
    return buf.getvalue().decode("utf-8")


def generate_qr_png(url: str) -> bytes:
    """Generate a downloadable PNG QR code for the given URL."""
    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=10, border=2)
    return buf.getvalue()
