from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl, SecretStr

from app.schemas.common import RunStatus
from app.schemas.finding import AuditEvent, Finding
from app.schemas.execution import TestResult
from app.schemas.scan import AppDocument, ScanResult
from app.schemas.testcase import TestCase


class CreateRunRequest(BaseModel):
    url: HttpUrl
    project_name: str = Field("", max_length=120)
    goal: str = Field("", max_length=600)
    success_text: str = Field("", max_length=200, description="Text or URL part that proves the goal was reached")
    test_data: dict[str, str] = Field(default_factory=dict, max_length=30)
    max_pages: int | None = Field(None, ge=1, le=50)
    site_username: str = Field("", max_length=200, description="Sign-in for the website under test")
    site_password: SecretStr = Field(SecretStr(""), max_length=200)


class ExecuteRequest(BaseModel):
    test_case_ids: list[str] = Field(min_length=1)
    persona_ids: list[str] = Field(min_length=1)
    keep_other_results: bool = False  # run only these personas; keep what the others already produced


class UpdateTestCasesRequest(BaseModel):
    test_cases: list[TestCase] = Field(max_length=40)


class RunSummary(BaseModel):
    id: str
    url: str
    project_name: str = ""
    goal: str = ""
    status: RunStatus
    engine: str
    model: str | None = None
    error: str | None = None
    created_at: str
    updated_at: str


class RunDetail(RunSummary):
    test_data_keys: list[str] = Field(default_factory=list)
    has_site_login: bool = False
    resume_from: str = ""  # stage a stopped run would continue from; empty when it cannot be resumed
    resume_note: str = ""
    persona_ids: list[str] = Field(default_factory=list)
    active_persona_ids: list[str] = Field(default_factory=list)  # those in the latest execution
    scan: ScanResult | None = None
    document: AppDocument | None = None
    test_cases: list[TestCase] = Field(default_factory=list)
    results: list[TestResult] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    audit: list[AuditEvent] = Field(default_factory=list)


class RunEvent(BaseModel):
    seq: int
    ts: str
    level: str = "info"
    stage: str
    message: str
