"""Finds and completes the sign-in form of the website under test."""

from __future__ import annotations

import asyncio
import re

from app.schemas.scan import LoginInfo, PageState, UIElement
from app.services.browser import BrowserSession

SUBMIT_NAME = re.compile(r"log ?in|sign ?in|continue|submit|next", re.I)


def find_login_form(state: PageState) -> tuple[UIElement, UIElement, UIElement] | None:
    """A login form has exactly one password box, one text/email box and a button."""
    fields = [e for e in state.elements if e.tag == "input" and not e.disabled
              and e.type in {"", "text", "email", "tel", "password"}]
    passwords = [e for e in fields if e.type == "password"]
    names = [e for e in fields if e.type != "password"]
    if len(passwords) != 1 or len(names) != 1:
        return None
    buttons = [e for e in state.elements if e.role == "button" and not e.disabled]
    submit = (next((e for e in buttons if e.is_submit), None)
              or next((e for e in buttons if SUBMIT_NAME.search(e.label)), None))
    return (names[0], passwords[0], submit) if submit else None


async def perform_login(browser: BrowserSession, state: PageState, username: str,
                        password: str) -> tuple[LoginInfo, PageState]:
    form = find_login_form(state)
    if form is None:
        return LoginInfo(message="No sign-in form was found on the first page."), state
    user_box, password_box, submit = form
    await browser.type_text(user_box, username)
    await browser.type_text(password_box, password)
    await browser.click(submit)
    after = await browser.state()
    for _ in range(4):  # slow sites: wait for the form to disappear or an error to show
        if find_login_form(after) is None or after.alerts:
            break
        await asyncio.sleep(1.5)
        after = await browser.state()
    if find_login_form(after) is None:
        return LoginInfo(form_found=True, attempted=True, success=True, message="Signed in."), after
    reason = after.alerts[0] if after.alerts else "The sign-in form is still shown."
    return LoginInfo(form_found=True, attempted=True, success=False, message=reason[:200]), after
