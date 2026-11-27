import pytest

from app.agents.scanner import TRANSACTION, control_key, signature, template_path
from app.schemas.scan import PageState, UIElement
from app.services.form_filler import field_key
from app.services.site_login import find_login_form


def element(**values):
    base = {"uid": "1", "tag": "button", "role": "button"}
    return UIElement(**{**base, **values})


def box(kind, name, uid):
    return element(uid=uid, tag="input", role="textbox", type=kind, name=name)


def test_login_form_is_recognised_but_signup_is_not():
    submit = element(uid="9", name="Login", is_submit=True)
    login = [box("text", "Username", "1"), box("password", "Password", "2"), submit]
    assert find_login_form(PageState(url="http://x/", elements=login))
    signup = [box("text", "Full name", "3"), *login]
    assert find_login_form(PageState(url="http://x/", elements=signup)) is None


def test_similar_controls_and_pages_are_grouped():
    assert template_path("http://x/item.html?id=4") == template_path("http://x/item.html?id=7")
    assert template_path("http://x/user/12") == "/user/:id"
    first = element(role="link", name="View A", test_id="item-4-title-link", href="http://x/p#")
    second = element(role="link", name="View B", test_id="item-0-title-link", href="http://x/p#")
    assert control_key(first) == control_key(second)


def test_multi_step_screens_on_one_address_are_distinct():
    a = PageState(url="http://x/checkout", headings=["Address"])
    b = PageState(url="http://x/checkout", headings=["Payment"])
    assert signature(a) != signature(b)


@pytest.mark.parametrize("label", ["Finish", "Pay now", "Place order", "Confirm payment"])
def test_purchase_controls_are_guarded(label):
    assert TRANSACTION.search(label)


def test_username_field_is_not_mistaken_for_a_name():
    assert field_key(element(tag="input", type="text", name="Username", input_name="user-name")) == "username"
    assert field_key(element(tag="input", type="text", name="First Name")) == "name"
