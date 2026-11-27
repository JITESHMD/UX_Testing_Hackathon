from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import Verdict
from app.schemas.scan import A11yViolation


class AgentAction(BaseModel):
    type: str = Field(pattern="^(click|fill|select|press|scroll|back|done|abandon|wait)$")
    uid: str = ""
    value: str = ""


class FrictionNote(BaseModel):
    type: str = Field(max_length=40)
    target: str = Field("", max_length=200)
    detail: str = Field("", max_length=400)


class Decision(BaseModel):
    """What the persona perceived and chose to do next (LLM or simulated)."""

    observation: str
    confusion: int = Field(1, ge=1, le=5)
    action: AgentAction
    would_abandon: bool = False
    friction: list[FrictionNote] = Field(default_factory=list)
    stuck: bool = False  # the agent itself found no next step (not proof of a UX defect)


class FrictionEvent(BaseModel):
    type: str
    step: int
    path: str
    element: str = ""
    detail: str = ""


class StepRecord(BaseModel):
    step: int
    url: str
    path: str
    screenshot: str | None = None
    observation: str
    confusion: int = 1
    action: str
    target: str = ""
    value: str = ""
    result: str = "ok"
    dwell_ms: int = 0
    dwell_estimated: bool = True
    friction: list[str] = Field(default_factory=list)
    a11y_violations: list[str] = Field(default_factory=list)
    timestamp: str = ""


class AssertionResult(BaseModel):
    kind: str
    value: str
    passed: bool
    actual: str = ""


class PageAudit(BaseModel):
    path: str
    step: int
    screenshot: str | None = None
    violations: list[A11yViolation] = Field(default_factory=list)


class TestResult(BaseModel):
    __test__ = False

    test_case_id: str
    test_title: str
    persona_id: str
    persona_name: str
    verdict: Verdict
    reason: str
    outcome: str = ""  # completed | abandoned | step_limit | error
    steps: list[StepRecord] = Field(default_factory=list)
    assertions: list[AssertionResult] = Field(default_factory=list)
    friction: list[FrictionEvent] = Field(default_factory=list)
    audits: list[PageAudit] = Field(default_factory=list)
    final_url: str = ""
    final_screenshot: str | None = None
    duration_ms: int = 0
    engine: str = ""
    model: str | None = None
    prompt_version: str = ""
    started_at: str = ""
