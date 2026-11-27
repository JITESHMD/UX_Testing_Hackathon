"""Decides which URLs the agent may open (basic SSRF protection)."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urldefrag, urlsplit

from app.core.exceptions import UnsafeTargetError
from config.settings import Settings


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def normalize(url: str) -> str:
    return urldefrag(url)[0]


def path_of(url: str) -> str:
    parts = urlsplit(url)
    return (parts.path or "/") + (f"?{parts.query}" if parts.query else "")


class UrlGuard:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def validate_target(self, url: str) -> str:
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise UnsafeTargetError("Only http and https URLs can be tested.")
        if parts.username or parts.password:
            raise UnsafeTargetError("URLs with a username or password are not allowed.")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if f"{parts.hostname}:{port}".lower() in self._settings.trusted_target_set:
            return url
        if self._settings.allow_private_targets:
            return url
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(parts.hostname, port, proto=socket.IPPROTO_TCP)}
        except socket.gaierror as exc:
            raise UnsafeTargetError(f"Could not resolve host '{parts.hostname}'.") from exc
        for address in addresses:
            if not ipaddress.ip_address(address.split("%")[0]).is_global:
                raise UnsafeTargetError(
                    "This URL points to a private or local network address. "
                    "To test it, add its host:port to TRUSTED_TARGETS in config/.env."
                )
        return url

    @staticmethod
    def same_origin(url: str, base_url: str) -> bool:
        return origin_of(url) == origin_of(base_url)
