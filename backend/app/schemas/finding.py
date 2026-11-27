from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import Severity


class Evidence(BaseModel):
    persona: str = ""
    test_case_id: str = ""
    step: int = 0
    path: str = ""
    screenshot: str | None = None
    note: str = ""


class ScoreBreakdown(BaseModel):
    personas: float = 0
    blocking: float = 0
    wcag: float = 0
    confusion: float = 0


class Finding(BaseModel):
    id: str
    title: str
    description: str
    category: str  # friction | accessibility
    issue_type: str
    path: str = ""
    element: str = ""
    personas: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    wcag: str | None = None
    severity: Severity
    score: float
    breakdown: ScoreBreakdown
    suggested_fix: str
    confidence: float
    source: str = ""  # axe | keyboard | persona
    status: str = "pending"  # pending | accepted | edited | dismissed


class ReviewRequest(BaseModel):
    action: str = Field(pattern="^(ACCEPT|EDIT|DISMISS|RESET)$")
    actor: str = Field("ux.lead", min_length=1, max_length=80)
    reason: str = Field("", max_length=600)
    title: str | None = Field(None, min_length=3, max_length=200)
    severity: Severity | None = None
    suggested_fix: str | None = Field(None, min_length=3, max_length=1500)


class AuditEvent(BaseModel):
    ts: str
    actor: str
    finding_id: str
    action: str
    field: str = ""
    before: str = ""
    after: str = ""
    reason: str = ""
