import pytest

from app.agents.analyst import AnalystAgent, score_finding, severity_for
from app.schemas.execution import FrictionEvent, PageAudit, StepRecord, TestResult
from app.schemas.scan import A11yViolation, ScanResult
from app.services.friction import FrictionDetector


def step(number, confusion=1, action="click"):
    return StepRecord(step=number, url="u", path="/p", observation="o", confusion=confusion,
                      action=action, dwell_ms=1000)


def test_score_follows_the_documented_formula():
    score, parts = score_finding(affected=2, total=3, blocking=True, wcag="AA", avg_confusion=4)
    assert (parts.personas, parts.blocking, parts.wcag, parts.confusion) == (2.67, 3.0, 1.4, 0.8)
    assert score == 7.9


@pytest.mark.parametrize("score,expected", [(7, "critical"), (6.9, "high"), (5, "high"), (3, "medium"), (2.9, "low")])
def test_severity_thresholds(score, expected):
    assert severity_for(score) == expected


def test_friction_rules():
    events = FrictionDetector().detect([step(1), step(2, confusion=5), step(3, action="back")],
                                       ["a", "b", "a"], case_type="journey", abandoned=True)
    assert {e.type for e in events} == {"hesitation", "wrong_path", "abandonment"}


def test_staying_on_one_screen_is_not_a_dead_end():
    events = FrictionDetector().detect([step(i) for i in range(1, 6)], ["a"] * 5,
                                       case_type="journey", abandoned=False)
    assert not [e for e in events if e.type == "dead_end"]


async def _analyse(results):
    class NoLLM:
        available = False

    class Reporter:
        def emit(self, *args, **kwargs): ...

    return await AnalystAgent(Reporter(), NoLLM()).run("r", ScanResult(base_url="http://x"), results, ["a", "b"])


def test_analyst_merges_duplicates_and_marks_the_blocker():
    import asyncio

    violation = A11yViolation(rule_id="label", wcag_level="A", targets=["input[name=card]"])
    results = [TestResult(
        test_case_id="TC-001", test_title="t", persona_id=persona, persona_name=persona, verdict="fail",
        reason="r", outcome="abandoned", engine="simulated", steps=[step(1, confusion=4)],
        audits=[PageAudit(path="/p", step=1, violations=[violation])],
        friction=[FrictionEvent(type="unclear_error", step=1, path="/p", element="Invalid input"),
                  FrictionEvent(type="missing_label", step=1, path="/p", element="card"),
                  FrictionEvent(type="abandonment", step=1, path="/p")]) for persona in ("a", "b")]
    findings = asyncio.run(_analyse(results))
    assert sorted(f.issue_type for f in findings) == ["label", "unclear_error"]
    blocker = next(f for f in findings if f.issue_type == "unclear_error")
    assert blocker.personas == ["a", "b"] and blocker.breakdown.blocking == 3
    assert [f.id for f in findings] == ["F-001", "F-002"]
