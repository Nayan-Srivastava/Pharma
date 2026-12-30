from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.core.config import get_settings  # noqa: E402


def run_backup(db_path: Path, backup_dir: Path, keep_days: int = 14) -> Path:
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    dest = backup_dir / f"pharma_backup_{stamp}.db"

    src_conn = sqlite3.connect(str(db_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(dest))
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    cutoff = datetime.now(timezone.utc) - timedelta(days=keep_days)
    for old_file in backup_dir.glob("pharma_backup_*.db"):
        try:
            mtime = datetime.fromtimestamp(old_file.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff:
                old_file.unlink()
        except OSError:
            pass

    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a hot SQLite backup.")
    parser.add_argument("--keep-days", type=int, default=14, help="Number of days to retain backups")
    args = parser.parse_args()

    settings = get_settings()
    dest = run_backup(settings.db_path, settings.backup_dir, keep_days=args.keep_days)
    print(f"Backup created: {dest}")


if __name__ == "__main__":
    main()
