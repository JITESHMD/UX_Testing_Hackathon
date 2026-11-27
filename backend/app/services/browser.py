"""High-level browser actions used by the agents, built on Playwright MCP."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from app.core.exceptions import BrowserError
from app.schemas.scan import PageState, UIElement
from app.services.mcp_client import PlaywrightMCPClient
from app.services.url_guard import UrlGuard

log = logging.getLogger(__name__)

COLLECT_JS = (Path(__file__).resolve().parent.parent / "js" / "collect.js").read_text(encoding="utf-8")

FOCUS_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const s = getComputedStyle(el);
  const outline = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
  return {uid: el.getAttribute('data-uxa-id') || '', tag: el.tagName.toLowerCase(),
          text: (el.getAttribute('aria-label') || el.innerText || el.getAttribute('name') || el.id || '').trim().slice(0, 60),
          visible_focus: outline || s.boxShadow !== 'none'};
}"""


class BrowserSession:
    def __init__(self, mcp: PlaywrightMCPClient, guard: UrlGuard, base_url: str) -> None:
        self.mcp = mcp
        self._guard = guard
        self.base_url = base_url

    async def navigate(self, url: str) -> None:
        self._guard.validate_target(url)
        await self.mcp.call("browser_navigate", {"url": url})

    async def resize(self, width: int, height: int) -> None:
        await self.mcp.call("browser_resize", {"width": width, "height": height})

    async def state(self) -> PageState:
        try:
            raw = await self.mcp.evaluate(COLLECT_JS)
        except BrowserError:
            await asyncio.sleep(0.6)  # the page may be mid-navigation
            raw = await self.mcp.evaluate(COLLECT_JS)
        return PageState.model_validate(raw)

    async def screenshot(self) -> bytes:
        response = await self.mcp.call("browser_take_screenshot", {"type": "jpeg", "scale": "css"})
        if not response.images:
            raise BrowserError("The browser returned no screenshot.")
        return response.images[0]

    async def enforce_origin(self) -> str | None:
        """If an action or redirect left the target site, go back. Returns the external URL."""
        url = await self.mcp.evaluate("() => location.href")
        if self._guard.same_origin(url, self.base_url):
            return None
        log.warning("Blocked navigation outside the target site")
        await self.navigate(self.base_url)
        return url

    # ---- actions --------------------------------------------------------
    async def click(self, element: UIElement) -> None:
        await self.mcp.call("browser_click", {"target": element.selector, "element": element.label})

    async def type_text(self, element: UIElement, text: str) -> None:
        await self.mcp.call("browser_type", {"target": element.selector, "element": element.label, "text": text})

    async def select(self, element: UIElement, option: str) -> None:
        await self.mcp.call("browser_select_option",
                            {"target": element.selector, "element": element.label, "values": [option]})

    async def press(self, key: str) -> None:
        await self.mcp.call("browser_press_key", {"key": key})

    async def scroll_to(self, element: UIElement) -> None:
        await self.mcp.evaluate(
            f"() => document.querySelector({json.dumps(element.selector)})?.scrollIntoView({{block: 'center'}})")

    async def scroll_page(self) -> None:
        await self.mcp.evaluate("() => window.scrollBy(0, Math.round(window.innerHeight * 0.8))")

    async def back(self) -> None:
        await self.mcp.call("browser_navigate_back")

    async def focused(self) -> dict | None:
        return await self.mcp.evaluate(FOCUS_JS)

    async def tab_to(self, uid: str, max_tabs: int) -> tuple[bool, int, bool]:
        """Move focus with Tab. Returns (reached, presses, focus_was_trapped)."""
        current = await self.focused()
        if current and current["uid"] == uid:
            return True, 0, False
        seen: list[str] = []
        for presses in range(1, max_tabs + 1):
            await self.press("Tab")
            current = await self.focused()
            key = f"{current['uid']}|{current['tag']}|{current['text']}" if current else "-"
            if current and current["uid"] == uid:
                return True, presses, False
            seen.append(key)
            recent = seen[-8:]
            # The same one or two elements keep receiving focus: a keyboard trap.
            if len(recent) == 8 and len(set(recent)) <= 2 and "-" not in recent:
                return False, presses, True
        return False, max_tabs, False
