from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.run import RunSummary


class Totals(BaseModel):
    runs: int = 0
    sites: int = 0
    screens: int = 0
    controls: int = 0
    test_cases: int = 0
    executions: int = 0
    steps: int = 0
    findings: int = 0
    ai_requests: int = 0
    ai_tokens: int = 0


class SiteStat(BaseModel):
    site: str
    runs: int


class PersonaStat(BaseModel):
    id: str
    name: str
    completed: int
    attempted: int


class DayCount(BaseModel):
    date: str
    runs: int
    passed: int = 0
    failed: int = 0
    blocked: int = 0


class RecentRun(RunSummary):
    screens: int = 0
    findings: int = 0
    passed: int = 0
    failed: int = 0
    blocked: int = 0
    executions: int = 0
    stage: str = ""  # the stage the run finished, is at, or stopped at


class DashboardStats(BaseModel):
    totals: Totals
    site: str = ""
    sites: list[SiteStat] = Field(default_factory=list)
    verdicts: dict[str, int]
    severities: dict[str, int]
    reviews: dict[str, int]
    statuses: dict[str, int]
    personas: list[PersonaStat]
    activity: list[DayCount]
    recent: list[RecentRun]
