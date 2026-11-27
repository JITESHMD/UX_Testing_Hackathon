"""Checks assertions in code. The AI never decides whether a test passed."""

from __future__ import annotations

import re

from app.schemas.execution import AssertionResult
from app.schemas.scan import PageState
from app.schemas.testcase import Assertion, AssertionKind
from app.services.browser import BrowserSession

NATIVE_INVALID_JS = ("() => [...document.querySelectorAll('form:not([novalidate]) :invalid')]"
                     ".map(e => e.validationMessage).filter(Boolean).slice(0, 3)")


def _search(pattern: str, text: str) -> re.Match | None:
    try:
        return re.search(pattern, text, re.I)
    except re.error:
        return re.search(re.escape(pattern), text, re.I)


def check_assertion(assertion: Assertion, state: PageState, page_text: str,
                    native_errors: list[str] | None = None) -> AssertionResult:
    kind, value = assertion.kind, assertion.value
    if kind != AssertionKind.ERROR_SHOWN and not value:
        return AssertionResult(kind=kind, value=value, passed=False, actual="The assertion has no value.")
    if kind == AssertionKind.URL_CONTAINS:
        passed, actual = value.lower() in state.url.lower(), state.url
    elif kind in (AssertionKind.TEXT_VISIBLE, AssertionKind.TEXT_ABSENT):
        match = _search(value, page_text)
        found = f"found '{match.group(0)[:120]}'" if match else f"not found; page shows: {page_text[:160]}"
        passed, actual = (bool(match) if kind == AssertionKind.TEXT_VISIBLE else not match), found
    elif kind == AssertionKind.ELEMENT_VISIBLE:
        match = next((e for e in state.elements if value.lower() in e.label.lower()), None)
        passed, actual = match is not None, f"found '{match.label}'" if match else "no control with that name"
    else:  # ERROR_SHOWN
        errors = state.alerts + (native_errors or [])
        passed, actual = bool(errors), "; ".join(errors[:3]) if errors else "no error message appeared"
    return AssertionResult(kind=kind, value=value, passed=passed, actual=actual)


class Verifier:
    async def verify(self, browser: BrowserSession, state: PageState,
                     assertions: list[Assertion]) -> list[AssertionResult]:
        text = " ".join((await browser.mcp.evaluate("() => document.body.innerText") or "").split())
        native = []
        if any(a.kind == AssertionKind.ERROR_SHOWN for a in assertions):
            native = await browser.mcp.evaluate(NATIVE_INVALID_JS) or []
        return [check_assertion(a, state, text, native) for a in assertions]
