"""Accessibility checks: axe-core rules plus a keyboard Tab test.

axe results are treated as facts; the AI model never invents or removes them.
"""

from __future__ import annotations

import logging

from app.core.exceptions import BrowserError
from app.schemas.scan import A11yViolation, KeyboardAudit, PageState
from app.services.browser import BrowserSession

log = logging.getLogger(__name__)

AXE_JS = """async () => {
  if (!window.axe) return null;
  const r = await window.axe.run(document, {resultTypes: ['violations'],
    runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
  return r.violations.map(v => ({rule_id: v.id, impact: v.impact || 'moderate', description: v.description,
    help: v.help, help_url: v.helpUrl, tags: v.tags,
    targets: v.nodes.slice(0, 5).map(n => n.target.join(' '))}));
}"""

# best-practice rules that mostly add noise to a UX report
IGNORED_RULES = {"region", "landmark-one-main", "page-has-heading-one"}


def wcag_level(tags: list[str]) -> str | None:
    if any(tag in {"wcag2a", "wcag21a", "wcag22a"} for tag in tags):
        return "A"
    if any(tag in {"wcag2aa", "wcag21aa", "wcag22aa"} for tag in tags):
        return "AA"
    if any(tag in {"wcag2aaa", "wcag21aaa"} for tag in tags):
        return "AAA"
    return None


class AccessibilityAuditor:
    async def run_axe(self, browser: BrowserSession) -> list[A11yViolation]:
        raw = await browser.mcp.evaluate(AXE_JS)
        if raw is None:
            raise BrowserError("axe-core is not available on this page.")
        return [
            A11yViolation(wcag_level=wcag_level(item.pop("tags", [])), **item)
            for item in raw if item["rule_id"] not in IGNORED_RULES
        ]

    async def keyboard_audit(self, browser: BrowserSession, state: PageState, max_tabs: int) -> KeyboardAudit:
        """Press Tab repeatedly from the current page and record what receives focus."""
        candidates = [e for e in state.elements if not e.disabled and e.role != "radio"
                      and (e.in_dialog or not state.dialog_open)]
        audit = KeyboardAudit(focusable_expected=len(candidates))
        reached: set[str] = set()
        no_focus_style: set[str] = set()
        sequence: list[str] = []
        names = {e.uid: e.label for e in state.elements}
        complete = False

        for _ in range(max_tabs):
            await browser.press("Tab")
            audit.tabs_pressed += 1
            current = await browser.focused()
            if current is None:
                sequence.append("-")
                continue
            key = current["uid"] or f"{current['tag']}:{current['text']}"
            if key in reached and sequence and key == next((s for s in sequence if s != "-"), None):
                # Wrapped round to the first stop. Cycling over 1-2 of many controls is a trap.
                if len(reached) <= 2 and len(candidates) > len(reached) + 1 and "-" not in sequence:
                    audit.trapped = True
                    audit.trap_elements = [names.get(k, k) for k in dict.fromkeys(sequence)]
                complete = True
                break
            sequence.append(key)
            reached.add(key)
            if not current["visible_focus"]:
                no_focus_style.add(names.get(current["uid"]) or current["text"] or current["tag"])
            recent = sequence[-8:]
            if len(recent) == 8 and len(set(recent)) <= 2 and "-" not in recent and len(candidates) > 2:
                audit.trapped = True
                audit.trap_elements = [names.get(k, k) for k in dict.fromkeys(recent)]
                break

        audit.reached = len(reached)
        # A pop-up may keep focus inside it, but then the keyboard must be able to close it.
        if state.dialog_open and not audit.trapped and complete and any(e.uid not in reached for e in candidates):
            await browser.press("Escape")
            if (await browser.state()).dialog_open:
                audit.trapped = True
                audit.trap_elements = [names.get(k, k) for k in dict.fromkeys(s for s in sequence if s != "-")]
        audit.no_visible_focus = sorted(no_focus_style)[:15]
        # Only claim "unreachable" when the whole page was walked, or focus is trapped.
        if complete or audit.trapped or audit.tabs_pressed < max_tabs:
            audit.unreachable = [e.label for e in candidates if e.uid not in reached][:15]
        return audit
