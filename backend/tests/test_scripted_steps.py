import asyncio

from app.agents.actors.base import ActorContext
from app.agents.actors.simulated_actor import SimulatedActor
from app.schemas.persona import Persona
from app.schemas.scan import PageState, UIElement
from app.schemas.testcase import ScriptStep, TestCase
from app.services.form_filler import main_submit


def button(uid, name, **extra):
    return UIElement(uid=uid, tag="button", role="button", name=name, **extra)


def actor(step, **persona):
    case = TestCase(id="TC-001", title="check", type="navigation", start_url="http://x/", objective="open it",
                    script=[step])
    return SimulatedActor(Persona(id="p", name="P", **persona), case, {})


def decide(who, elements):
    context = ActorContext(state=PageState(url="http://x/", elements=elements), screenshot=b"", step=1)
    return asyncio.run(who.decide(context))


def test_hesitating_at_an_icon_does_not_use_up_the_step():
    who = actor(ScriptStep(action="click", target="Cart"), understands_icon_only=False)
    icons = [button("1", "Cart", icon_only=True)]
    assert decide(who, icons).action.type == "wait" and not who.script_finished
    assert decide(who, icons).action.type == "click" and who.script_finished


def test_cancel_is_never_treated_as_the_submit_button():
    elements = [button("1", "Cancel", is_submit=True), button("2", "Continue", is_submit=True)]
    assert main_submit(elements).label == "Continue"
    # also for a saved test case that already names Cancel
    assert decide(actor(ScriptStep(action="submit_empty", target="Cancel")), elements).action.uid == "2"
