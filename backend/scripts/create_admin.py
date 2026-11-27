"""Create the administrator account, or reset its password. The password is typed privately."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.exceptions import AppError  # noqa: E402
from app.repositories.database import Database  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402
from app.services.auth_service import MIN_PASSWORD_LENGTH, AuthService  # noqa: E402
from config.settings import get_settings  # noqa: E402


def main() -> int:
    if not sys.stdin.isatty():
        print("Run this in an interactive terminal so the password stays private.")
        return 2
    settings = get_settings()
    auth = AuthService(UserRepository(Database(settings.database_url)), settings)
    username = input("Admin username [admin]: ").strip() or "admin"
    password = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters, not shown): ")
    if password != getpass.getpass("Repeat the password: "):
        print("The passwords do not match.")
        return 1
    try:
        created = auth.create_or_reset_user(username, password)
    except AppError as exc:
        print(exc.message)
        return 1
    print(f"Account '{username}' {'created' if created else 'password reset'}. You can now sign in.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
