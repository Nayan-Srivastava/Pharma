from __future__ import annotations

import getpass
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import init_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.services.store_service import update_admin_password  # noqa: E402


def main() -> None:
    settings = get_settings()
    init_db(settings)

    pw1 = getpass.getpass(f"New password for '{settings.admin_user}' (min 8 chars): ")
    if len(pw1) < 8:
        print("Error: password must be at least 8 characters.", file=sys.stderr)
        sys.exit(1)
    pw2 = getpass.getpass("Confirm password: ")
    if pw1 != pw2:
        print("Error: passwords do not match.", file=sys.stderr)
        sys.exit(1)

    update_admin_password(settings.db_path, settings.admin_user, hash_password(pw1))
    print(f"Updated password for '{settings.admin_user}'.")


if __name__ == "__main__":
    main()
