"""Thin client for the Playwright MCP server (one server process per session)."""

from __future__ import annotations

import base64
import json
import logging
import shutil
import tempfile
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.exceptions import BrowserError
from config.settings import Settings

log = logging.getLogger(__name__)


@dataclass
class ToolResponse:
    text: str = ""
    images: list[bytes] = field(default_factory=list)


class PlaywrightMCPClient:
    def __init__(self, session: ClientSession, timeout_seconds: int) -> None:
        self._session = session
        self._timeout = timeout_seconds

    async def call(self, tool: str, arguments: dict[str, Any] | None = None) -> ToolResponse:
        log.debug("MCP call %s", tool)  # arguments are not logged: they may hold test data
        try:
            async with _timeout(self._timeout):
                result = await self._session.call_tool(tool, arguments or {})
        except TimeoutError as exc:
            raise BrowserError(f"Browser tool '{tool}' timed out after {self._timeout}s.") from exc
        except Exception as exc:
            raise BrowserError(f"Browser tool '{tool}' failed: {exc}") from exc

        response = ToolResponse()
        for item in result.content:
            if item.type == "text":
                response.text += item.text
            elif item.type == "image":
                response.images.append(base64.b64decode(item.data))
        if getattr(result, "is_error", False) or getattr(result, "isError", False):
            message = response.text.replace("### Error", "").strip().splitlines()
            raise BrowserError(f"{tool}: {message[0] if message else 'unknown browser error'}")
        return response

    async def evaluate(self, function: str) -> Any:
        response = await self.call("browser_evaluate", {"function": function})
        marker = "### Result"
        start = response.text.find(marker)
        if start < 0:
            raise BrowserError("The browser did not return a script result.")
        payload = response.text[start + len(marker):].lstrip()
        if payload.startswith("undefined"):
            return None
        try:
            return json.JSONDecoder().raw_decode(payload)[0]
        except json.JSONDecodeError as exc:
            raise BrowserError("The browser returned an unreadable script result.") from exc


@asynccontextmanager
async def _timeout(seconds: int):
    import asyncio

    async with asyncio.timeout(seconds):
        yield


class MCPSessionFactory:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def cli_path(self):
        return self._settings.mcp_runtime_dir / "node_modules" / "@playwright" / "mcp" / "cli.js"

    @property
    def axe_path(self):
        return self._settings.mcp_runtime_dir / "node_modules" / "axe-core" / "axe.min.js"

    def check(self) -> str | None:
        """Return a problem description, or None when MCP can be started."""
        if not self._settings.resolve_node():
            return "Node.js 20+ was not found. Set NODE_BIN in config/.env."
        if not self.cli_path.is_file() or not self.axe_path.is_file():
            return "Playwright MCP is not installed. Run `npm install` in backend/mcp_runtime."
        return None

    @asynccontextmanager
    async def session(self) -> AsyncIterator[PlaywrightMCPClient]:
        """A fresh, isolated browser. Must be entered and exited in the same task."""
        problem = self.check()
        if problem:
            raise BrowserError(problem)
        settings = self._settings
        output_dir = tempfile.mkdtemp(prefix="uxa-mcp-")
        args = [
            str(self.cli_path),
            "--isolated",
            "--browser", "chromium",
            "--output-dir", output_dir,
            "--snapshot-mode", "none",
            "--init-script", str(self.axe_path),  # makes window.axe available on every page
            "--viewport-size", f"{settings.viewport_width}x{settings.viewport_height}",
            "--sandbox" if settings.browser_sandbox else "--no-sandbox",
        ]
        if settings.headless:
            args.append("--headless")
        # The MCP SDK passes only a minimal safe environment to the child, so API keys stay here.
        params = StdioServerParameters(command=settings.resolve_node(), args=args, cwd=str(settings.mcp_runtime_dir))
        started = False
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    async with _timeout(settings.mcp_timeout_seconds):
                        await session.initialize()
                    started = True
                    yield PlaywrightMCPClient(session, settings.mcp_timeout_seconds)
        except BaseExceptionGroup as group:
            # The SDK's task groups wrap errors; surface the real one.
            error: BaseException = group
            while isinstance(error, BaseExceptionGroup):
                error = error.exceptions[0]
            if isinstance(error, Exception) and not started:
                raise BrowserError(f"Could not start Playwright MCP: {error}") from group
            raise error from group
        finally:
            shutil.rmtree(output_dir, ignore_errors=True)
