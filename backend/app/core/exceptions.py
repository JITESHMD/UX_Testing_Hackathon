"""Application exception hierarchy.

Each error carries an HTTP status and a stable ``code`` so the API returns one
consistent error shape: {"error": {"code": ..., "message": ..., "details": ...}}.
"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, details: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class InvalidStateError(AppError):
    status_code = 409
    code = "invalid_state"


class ValidationFailed(AppError):
    status_code = 422
    code = "validation_failed"


class UnsafeTargetError(AppError):
    status_code = 422
    code = "unsafe_target"


class AuthError(AppError):
    status_code = 401
    code = "unauthorized"


class BrowserError(AppError):
    status_code = 502
    code = "browser_error"


class LLMError(AppError):
    status_code = 502
    code = "llm_error"


class TooManyAttempts(AppError):
    status_code = 429
    code = "too_many_attempts"
