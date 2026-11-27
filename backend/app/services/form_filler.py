"""Fills forms with dummy test data (used by the crawler and by the rule-based persona)."""

from __future__ import annotations

import re

from app.schemas.scan import PageState, UIElement
from app.services.browser import BrowserSession

# Values a user would type. Run-level test data overrides these.
DEFAULT_TEST_DATA = {
    "username": "test.user", "name": "Test User", "email": "test.user@example.com", "password": "Test@12345",
    "phone": "9876543210", "address": "12 Test Street", "city": "Chennai", "postcode": "600001",
    "card_number": "4242 4242 4242 4242", "expiry": "12/30", "cvv": "123",
}

# (keywords found in the field's label/name/autocomplete, test-data key). First match wins.
FIELD_KEYS = [
    (r"promo|coupon|discount|voucher", "promo_code"), (r"e-?mail", "email"),
    (r"user ?name|user ?id|login ?id", "username"),
    (r"name on card|cardholder|cc-name", "name"),
    (r"cvv|cvc|security code|cc-csc", "cvv"),  # before password: CVV boxes are often type=password
    (r"password", "password"),
    (r"expir|valid thru|mm ?/ ?yy|cc-exp", "expiry"), (r"card|cc-number", "card_number"),
    (r"phone|mobile|\btel\b", "phone"), (r"post|zip|pin ?code", "postcode"), (r"city|town", "city"),
    (r"address|street", "address"), (r"name", "name"),
]
NOT_FILLED = {"submit", "button", "search", "checkbox", "radio", "file", "hidden", "image", "reset", "range", "color"}


# Many sites leave "Cancel" or "Back" buttons inside a form with the default type, which is also "submit".
NOT_A_SUBMIT = re.compile(r"cancel|back|close|reset|clear|dismiss|previous", re.I)


def main_submit(elements: list[UIElement]) -> UIElement | None:
    """The button that sends the form forward, never one that abandons it."""
    return next((e for e in elements if e.is_submit and not e.disabled and not NOT_A_SUBMIT.search(e.label)), None)


def field_key(element: UIElement) -> str | None:
    if element.tag not in {"input", "textarea"} or element.type in NOT_FILLED:
        return None
    described = " ".join((element.name, element.placeholder, element.input_name, element.autocomplete,
                          element.type)).lower().replace("_", " ").replace("-", " ")
    return next((key for pattern, key in FIELD_KEYS if re.search(pattern, described)), None)


def _empty_fields(state: PageState) -> list[UIElement]:
    return [e for e in state.elements if e.tag in {"input", "textarea"} and e.type not in NOT_FILLED
            and not e.disabled and not e.value]


def has_empty_fields(state: PageState) -> bool:
    return bool(_empty_fields(state))


async def fill_fields(browser: BrowserSession, state: PageState, test_data: dict[str, str]) -> PageState:
    data = {**DEFAULT_TEST_DATA, **test_data}
    for element in _empty_fields(state):
        key = field_key(element)
        if key == "promo_code" and key not in data:
            continue
        value = data.get(key or "", "test")
        if element.type == "number":
            value = "1"
        elif element.type == "date":
            value = "2026-12-31"
        await browser.type_text(element, value)
    for element in state.elements:
        if element.tag == "select" and element.required and element.options and not element.value:
            await browser.select(element, element.options[0])
        elif element.type == "checkbox" and element.required and not element.checked:
            await browser.click(element)
    radios: dict[str, list[UIElement]] = {}
    for element in state.elements:
        if element.type == "radio":
            radios.setdefault(element.input_name, []).append(element)
    for group in radios.values():
        if not any(e.checked for e in group):
            await browser.click(group[0])
    return await browser.state()
