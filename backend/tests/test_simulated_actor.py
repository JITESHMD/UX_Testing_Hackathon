import pytest

from app.agents.actors.simulated_actor import SimulatedActor
from app.schemas.persona import Persona
from app.schemas.scan import UIElement
from app.schemas.testcase import TestCase


def actor():
    case = TestCase(id="TC-001", title="journey", start_url="http://x/", objective="buy shoes")
    return SimulatedActor(Persona(id="p", name="P"), case, {})


def box(name, input_name, kind="text"):
    return UIElement(uid="1", tag="input", role="textbox", name=name, input_name=input_name, type=kind)


@pytest.mark.parametrize("element,expected", [
    (box("CVV (3 digits on the back)", "cvv", "password"), "cvv"),
    (box("Password", "password", "password"), "password"),
    (box("", "cardnumber"), "card_number"),
    (box("Name on card", "cc-name"), "name"),
    (box("Email address", "email", "email"), "email"),
])
def test_fields_get_the_right_kind_of_test_data(element, expected):
    assert actor()._field_key(element) == expected


def test_sensitive_values_are_masked_in_step_records():
    assert actor().mask("4242424242424242") == "••••"
    assert actor().mask("Chennai") == "Chennai"
