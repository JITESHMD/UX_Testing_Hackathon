from __future__ import annotations

from pydantic import BaseModel, Field, SecretStr


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: SecretStr = Field(min_length=1, max_length=200)


class UserInfo(BaseModel):
    username: str


class LoginResponse(BaseModel):
    token: str
    media_token: str  # may only read screenshots; used in <img> addresses
    expires_at: float
    user: UserInfo
