"""FastAPI dependencies that require a signed-in user."""

from __future__ import annotations

from fastapi import Header, Query, Request

from app.schemas.auth import UserInfo


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def require_user(request: Request, authorization: str | None = Header(default=None)) -> UserInfo:
    return request.app.state.container.auth.authenticate(bearer_token(authorization))


def require_viewer(request: Request, authorization: str | None = Header(default=None),
                   media: str | None = Query(default=None, description="Read-only token for <img> addresses")) -> UserInfo:
    auth = request.app.state.container.auth
    token = bearer_token(authorization)
    return auth.authenticate(token) if token else auth.authenticate_media(media or "")
