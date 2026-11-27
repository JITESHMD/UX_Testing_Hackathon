"""Persistence for application users and their sign-in sessions."""

from __future__ import annotations

from sqlalchemy import delete, func, select

from app.repositories.database import Database, SessionRow, UserRow
from app.schemas.common import utc_now


class UserRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def count(self) -> int:
        with self._db.session() as session:
            return session.scalar(select(func.count()).select_from(UserRow)) or 0

    def find(self, username: str) -> UserRow | None:
        with self._db.session() as session:
            return session.scalar(select(UserRow).where(func.lower(UserRow.username) == username.lower()))

    def get(self, user_id: int) -> UserRow | None:
        with self._db.session() as session:
            return session.get(UserRow, user_id)

    def upsert(self, username: str, password_hash: str) -> bool:
        """Create the user, or reset the password and sign out all sessions. True if created."""
        with self._db.session.begin() as session:
            row = session.scalar(select(UserRow).where(func.lower(UserRow.username) == username.lower()))
            if row is None:
                session.add(UserRow(username=username, password_hash=password_hash, created_at=utc_now()))
                return True
            row.password_hash = password_hash
            session.execute(delete(SessionRow).where(SessionRow.user_id == row.id))
            return False

    def add_session(self, token_hash: str, media_hash: str, user_id: int, expires_at: float, now: float) -> None:
        with self._db.session.begin() as session:
            session.execute(delete(SessionRow).where(SessionRow.expires_at < now))
            session.add(SessionRow(token_hash=token_hash, media_hash=media_hash, user_id=user_id,
                                   expires_at=expires_at))
            row = session.get(UserRow, user_id)
            if row:
                row.last_login_at = utc_now()

    def session_by_token(self, token_hash: str) -> SessionRow | None:
        with self._db.session() as session:
            return session.get(SessionRow, token_hash)

    def session_by_media(self, media_hash: str) -> SessionRow | None:
        with self._db.session() as session:
            return session.scalar(select(SessionRow).where(SessionRow.media_hash == media_hash))

    def delete_session(self, token_hash: str) -> None:
        with self._db.session.begin() as session:
            session.execute(delete(SessionRow).where(SessionRow.token_hash == token_hash))
