import asyncio

import pytest

from app.agents.executor import ExecutorAgent, _Attempt
from app.schemas.execution import AgentAction, Decision, StepRecord
from app.schemas.persona import Persona
from app.schemas.scan import PageState, UIElement


class Browser:
    def __init__(self):
        self.calls = []

    async def click(self, element):
        self.calls.append("click")

    async def select(self, element, value):
        self.calls.append("select")

    async def enforce_origin(self):
        return None

    async def state(self):
        return PageState(url="http://x/", text=str(len(self.calls)))


@pytest.mark.parametrize("kind,model_action", [("radio", "select"), ("checkbox", "fill"), ("radio", "click")])
def test_radios_and_checkboxes_are_clicked(kind, model_action):
    element = UIElement(uid="1", tag="input", role=kind, type=kind, name="Standard")
    decision = Decision(observation="o", action=AgentAction(type=model_action, uid="1"))
    record = StepRecord(step=1, url="u", path="/", observation="o", action=model_action)
    browser = Browser()
    executor = ExecutorAgent.__new__(ExecutorAgent)
    result, _ = asyncio.run(executor._perform(browser, None, PageState(url="http://x/"), element, decision,
                                              Persona(id="p", name="P"), _Attempt(), record, False))
    assert (result, browser.calls, record.action) == ("ok", ["click"], "click")
