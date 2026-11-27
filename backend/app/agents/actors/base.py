"""A persona actor looks at a page and decides the next action."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.schemas.execution import Decision
from app.schemas.persona import Persona
from app.schemas.scan import PageState
from app.schemas.testcase import TestCase
from app.services.form_filler import DEFAULT_TEST_DATA

SENSITIVE_KEYS = ("password", "card", "cvv", "secret", "token", "pin")


@dataclass
class ActorContext:
    state: PageState
    screenshot: bytes
    step: int
    last_result: str = "start"
    history: list[str] = field(default_factory=list)


class PersonaActor(ABC):
    engine: str = ""

    def __init__(self, persona: Persona, case: TestCase, test_data: dict[str, str]) -> None:
        self.persona = persona
        self.case = case
        self.user_data = test_data
        self.test_data = {**DEFAULT_TEST_DATA, **test_data}

    @property
    def script_finished(self) -> bool:
        """True once a fixed script has been fully performed (rule-based actor only)."""
        return False

    @abstractmethod
    async def decide(self, context: ActorContext) -> Decision: ...

    def resolve_value(self, value: str) -> str:
        """Replace {{key}} placeholders, so the AI model never needs the real values."""
        for key, real in self.test_data.items():
            value = value.replace("{{" + key + "}}", real)
        return value

    def mask(self, value: str) -> str:
        """Hide sensitive values before they are stored in a step record."""
        for key, real in self.test_data.items():
            if real and real.replace(" ", "") == value.replace(" ", "") and any(s in key.lower() for s in SENSITIVE_KEYS):
                return "••••"
        return value
