from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def _load_or_create_secret(data_dir: Path) -> str:
    env_secret = os.environ.get("PHARMA_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret
    data_dir.mkdir(parents=True, exist_ok=True)
    secret_file = data_dir / ".secret_key"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


@dataclass(frozen=True)
class Settings:
    """Application configuration loaded from environment variables / .env."""

    data_dir: Path
    db_path: Path
    media_dir: Path
    backup_dir: Path
    tmp_dir: Path
    secret_key: str
    admin_user: str
    admin_initial_password: str
    https_only: bool
    site_url: str
    database_url: str = ""
    log_level: str = "INFO"
    items_per_page: int = 25
    stock_reminder_days: int = 6
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_photo_bytes: int = 5 * 1024 * 1024    # 5 MB raw upload

    @property
    def db_target(self) -> Path | str:
        return self.database_url if self.database_url else self.db_path


def get_settings() -> Settings:
    """Build immutable Settings from environment variables."""
    data_dir = Path(os.environ.get("PHARMA_DATA_DIR", str(BASE_DIR / "data")))
    db_path = Path(os.environ.get("PHARMA_DB_PATH", str(data_dir / "pharma.db")))
    media_dir = Path(os.environ.get("PHARMA_MEDIA_DIR", str(data_dir / "media")))
    backup_dir = Path(os.environ.get("PHARMA_BACKUP_DIR", str(data_dir / "backups")))
    tmp_dir = Path(os.environ.get("PHARMA_TMP_DIR", str(data_dir / "tmp")))
    return Settings(
        data_dir=data_dir,
        db_path=db_path,
        media_dir=media_dir,
        backup_dir=backup_dir,
        tmp_dir=tmp_dir,
        secret_key=_load_or_create_secret(data_dir),
        admin_user=os.environ.get("PHARMA_ADMIN_USER", "admin").strip() or "admin",
        admin_initial_password=os.environ.get("PHARMA_ADMIN_PASSWORD", "").strip(),
        https_only=os.environ.get("PHARMA_HTTPS_ONLY", "false").lower() in ("1", "true", "yes"),
        site_url=os.environ.get("PHARMA_SITE_URL", "").strip().rstrip("/"),
        database_url=os.environ.get("DATABASE_URL", "").strip(),
        log_level=os.environ.get("PHARMA_LOG_LEVEL", "INFO").strip().upper() or "INFO",
    )
