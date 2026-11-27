from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas.scan import PageState
from app.schemas.testcase import Assertion
from app.services.verifier import check_assertion


def test_assertions_are_checked_in_code():
    state = PageState(url="http://x/order-confirmed.html", alerts=[])
    assert check_assertion(Assertion(kind="url_contains", value="/order-confirmed"), state, "").passed
    assert not check_assertion(Assertion(kind="text_visible", value="thank you"), state, "Cart").passed
    assert not check_assertion(Assertion(kind="error_shown"), state, "").passed
    assert not check_assertion(Assertion(kind="text_visible", value=""), state, "x").passed
    assert check_assertion(Assertion(kind="text_visible", value="(unclosed"), state, "an (unclosed one").passed
