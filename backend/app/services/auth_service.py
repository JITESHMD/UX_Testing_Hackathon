"""Sign-in: scrypt password hashes, random expiring sessions and attempt limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import time

from app.core.exceptions import AuthError, TooManyAttempts, ValidationFailed
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginResponse, UserInfo
from config.settings import Settings

log = logging.getLogger("auth")

MIN_PASSWORD_LENGTH = 10
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "$".join(["scrypt", str(_N), str(_R), str(_P), base64.b64encode(salt).decode(),
                     base64.b64encode(digest).decode()])


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(actual, base64.b64decode(digest))
    except ValueError:
        return False


# Checked when the user does not exist, so response time does not reveal valid usernames.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(24))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings) -> None:
        self._users = users
        self._settings = settings
        self._failures: dict[str, list[float]] = {}

    @property
    def setup_required(self) -> bool:
        return self._users.count() == 0

    def create_or_reset_user(self, username: str, password: str) -> bool:
        username = username.strip()
        if not 3 <= len(username) <= 80:
            raise ValidationFailed("The username must be 3 to 80 characters.")
        if len(password) < MIN_PASSWORD_LENGTH or password.lower() == username.lower():
            raise ValidationFailed(f"The password needs at least {MIN_PASSWORD_LENGTH} characters "
                                   "and must differ from the username.")
        created = self._users.upsert(username, hash_password(password))
        log.info("Administrator account %s", "created" if created else "password reset")
        return created

    # ---- attempt limiting (per account and per client address) ------------
    def _recent(self, key: str) -> list[float]:
        cutoff = time.time() - self._settings.login_lock_minutes * 60
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        self._failures[key] = recent
        return recent

    def login(self, username: str, password: str, client: str) -> LoginResponse:
        keys = [f"user:{username.lower()}", f"client:{client}"]
        limits = [self._settings.login_max_attempts, self._settings.login_max_attempts * 4]
        if any(len(self._recent(key)) >= limit for key, limit in zip(keys, limits)):
            log.warning("Sign-in blocked after too many attempts")
            raise TooManyAttempts(f"Too many failed attempts. Try again in {self._settings.login_lock_minutes} minutes.")
        user = self._users.find(username.strip())
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
        if not user or not valid:
            for key in keys:
                self._failures.setdefault(key, []).append(time.time())
            log.warning("Failed sign-in attempt")
            raise AuthError("The username or password is incorrect.")
        for key in keys:
            self._failures.pop(key, None)
        token, media = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = time.time()
        expires = now + self._settings.session_hours * 3600
        self._users.add_session(_digest(token), _digest(media), user.id, expires, now)
        log.info("User signed in")
        return LoginResponse(token=token, media_token=media, expires_at=expires, user=UserInfo(username=user.username))

    def _resolve(self, session) -> UserInfo:
        if session is None or session.expires_at < time.time():
            raise AuthError("Please sign in.")
        user = self._users.get(session.user_id)
        if user is None:
            raise AuthError("Please sign in.")
        return UserInfo(username=user.username)

    def authenticate(self, token: str) -> UserInfo:
        return self._resolve(self._users.session_by_token(_digest(token)) if token else None)

    def authenticate_media(self, token: str) -> UserInfo:
        return self._resolve(self._users.session_by_media(_digest(token)) if token else None)

    def logout(self, token: str) -> None:
        self._users.delete_session(_digest(token))
