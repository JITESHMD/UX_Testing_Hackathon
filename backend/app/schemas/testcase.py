from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class AssertionKind(StrEnum):
    URL_CONTAINS = "url_contains"
    TEXT_VISIBLE = "text_visible"      # value is a case-insensitive regular expression
    TEXT_ABSENT = "text_absent"
    ELEMENT_VISIBLE = "element_visible"
    ERROR_SHOWN = "error_shown"        # value unused


class Assertion(BaseModel):
    kind: AssertionKind
    value: str = Field("", max_length=300)


class ScriptStep(BaseModel):
    """Optional fixed action used by the simulated actor for narrow checks."""

    action: str = Field(pattern="^(click|submit_empty)$")
    target: str = Field(max_length=200)


class TestCase(BaseModel):
    __test__ = False  # stop pytest from collecting this class

    id: str = Field(max_length=20)
    title: str = Field(min_length=3, max_length=200)
    type: str = Field("journey", pattern="^(journey|navigation|form_validation|content)$")
    priority: str = Field("medium", pattern="^(high|medium|low)$")
    start_url: str = Field(max_length=2000)
    objective: str = Field(min_length=3, max_length=800)
    steps: list[str] = Field(default_factory=list, max_length=30)
    script: list[ScriptStep] = Field(default_factory=list, max_length=10)
    assertions: list[Assertion] = Field(default_factory=list, max_length=8)
    requires_login: bool = True  # sign in to the website first (ignored when no credentials were given)
    approved: bool = False
