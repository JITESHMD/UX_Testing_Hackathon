"""Analyst agent: de-duplicates problems, scores severity and suggests fixes."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from app.agents.base import BaseAgent, RunReporter
from app.agents.knowledge import ISSUES
from app.core.exceptions import LLMError
from app.schemas.common import Severity
from app.schemas.execution import TestResult
from app.schemas.finding import Evidence, Finding, ScoreBreakdown
from app.schemas.scan import A11yViolation, ScanResult
from app.services.llm import LLMClient

WCAG_WEIGHT = {"A": 1.0, "AA": 0.7, "AAA": 0.4, None: 0.0}
# Problems that can directly cause a persona to give up, most specific first.
ROOT_CAUSES = ["keyboard_trap", "keyboard_unreachable", "unclear_error", "blocking_dialog", "unrecognised_icon",
               "hidden_feature", "missing_label", "confusing_layout", "dead_end"]
WCAG_FOR_ISSUE = {"keyboard_trap": "A", "keyboard_unreachable": "A", "focus_not_visible": "AA",
                  "unclear_error": "A", "missing_label": "A", "small_target": "AA"}


def severity_for(score: float) -> Severity:
    if score >= 7:
        return Severity.CRITICAL
    if score >= 5:
        return Severity.HIGH
    if score >= 3:
        return Severity.MEDIUM
    return Severity.LOW


def score_finding(affected: int, total: int, blocking: bool, wcag: str | None,
                  avg_confusion: float) -> tuple[float, ScoreBreakdown]:
    """score = 4*personas share + 3*blocking + 2*WCAG weight + 1*(confusion/5)."""
    parts = ScoreBreakdown(
        personas=round(4 * affected / max(total, 1), 2), blocking=3.0 if blocking else 0.0,
        wcag=round(2 * WCAG_WEIGHT.get(wcag, 0.0), 2), confusion=round(avg_confusion / 5, 2))
    return round(parts.personas + parts.blocking + parts.wcag + parts.confusion, 1), parts


def clean_path(path: str) -> str:
    return urlsplit(path).path if path else ""


@dataclass
class _Group:
    category: str
    issue_type: str
    path: str
    element: str
    source: str
    wcag: str | None = None
    title: str = ""
    description: str = ""
    fix: str = ""
    blocking: bool = False
    personas: set[str] = field(default_factory=set)
    confusion: list[int] = field(default_factory=list)
    evidence: dict[tuple, Evidence] = field(default_factory=dict)
    paths: set[str] = field(default_factory=set)

    def add(self, evidence: Evidence, confusion: int | None = None) -> None:
        if evidence.persona:
            self.personas.add(evidence.persona)
        if confusion:
            self.confusion.append(confusion)
        self.paths.add(evidence.path)
        self.evidence.setdefault((evidence.persona, evidence.path), evidence)


class _Rewrite(BaseModel):
    id: str
    title: str
    description: str
    suggested_fix: str


class _Rewrites(BaseModel):
    findings: list[_Rewrite] = Field(default_factory=list)


class AnalystAgent(BaseAgent):
    name = "analyst"

    def __init__(self, reporter: RunReporter, llm: LLMClient) -> None:
        super().__init__(reporter)
        self._llm = llm

    async def run(self, run_id: str, scan: ScanResult, results: list[TestResult],
                  persona_ids: list[str]) -> list[Finding]:
        groups: dict[tuple, _Group] = {}
        self._add_scan_issues(groups, scan)
        self._add_persona_axe(groups, results)
        self._add_friction(groups, results)
        self._merge_overlaps(groups)
        findings = self._build(groups, len(persona_ids), results)
        if self._llm.available and findings:
            await self._polish(run_id, findings)
        self.report(run_id, f"{len(findings)} prioritised finding(s) after removing duplicates")
        return findings

    # ---- collection -----------------------------------------------------
    def _axe_group(self, groups, violation: A11yViolation) -> _Group:
        # Same rule on the same element (e.g. a header button) is ONE finding across pages.
        element = violation.targets[0] if violation.targets else ""
        key = ("axe", violation.rule_id, element)
        if key not in groups:
            title, fix = ISSUES.get(violation.rule_id, (violation.help, violation.help + f". See {violation.help_url}"))
            groups[key] = _Group("accessibility", violation.rule_id, "", element, "axe", wcag=violation.wcag_level,
                                 title=title, fix=fix,
                                 description=f"axe-core rule '{violation.rule_id}' failed: {violation.description} "
                                             f"({violation.help_url})")
        return groups[key]

    def _add_scan_issues(self, groups, scan: ScanResult) -> None:
        for page in scan.pages:
            path = clean_path(page.path)
            for violation in page.a11y:
                self._axe_group(groups, violation).add(Evidence(path=path, screenshot=page.screenshot, note="scan"))
            audit = page.keyboard
            if not audit:
                continue
            checks = [("keyboard_trap", audit.trapped, path, ", ".join(audit.trap_elements)),
                      ("focus_not_visible", bool(audit.no_visible_focus), "", ", ".join(audit.no_visible_focus[:6])),
                      ("keyboard_unreachable", bool(audit.unreachable) and not audit.trapped, path,
                       ", ".join(audit.unreachable[:6]))]
            for issue, present, key_path, detail in checks:
                if present:
                    group = self._friction_group(groups, issue, key_path, "", "keyboard", "accessibility")
                    group.description = group.description or f"Keyboard Tab test: {detail}."
                    group.add(Evidence(path=path, screenshot=page.screenshot, note=f"Tab test: {detail}"))

    def _add_persona_axe(self, groups, results: list[TestResult]) -> None:
        for result in results:
            for audit in result.audits:
                for violation in audit.violations:
                    self._axe_group(groups, violation).add(Evidence(
                        persona=result.persona_id, test_case_id=result.test_case_id, step=audit.step,
                        path=clean_path(audit.path), screenshot=audit.screenshot, note="seen by persona"))

    def _friction_group(self, groups, issue: str, path: str, element: str, source: str,
                        category: str = "friction") -> _Group:
        key = (issue, path, element.lower())
        if key not in groups:
            title, fix = ISSUES.get(issue, (issue.replace("_", " ").capitalize(), "Review this step in the replay."))
            groups[key] = _Group(category, issue, path, element, source, wcag=WCAG_FOR_ISSUE.get(issue),
                                 title=title, fix=fix)
        return groups[key]

    def _add_friction(self, groups, results: list[TestResult]) -> None:
        for result in results:
            steps = {s.step: s for s in result.steps}
            specific = [e for e in result.friction if e.type not in {"hesitation", "abandonment"}]
            covered_steps = {e.step for e in specific}
            abandoned = result.outcome == "abandoned"
            cause = None
            if abandoned and result.steps:
                last_path = clean_path(result.steps[-1].path)
                nearby = [e for e in specific if clean_path(e.path) == last_path and e.type in ROOT_CAUSES]
                cause = min(nearby, key=lambda e: (ROOT_CAUSES.index(e.type), -e.step), default=None)
            for event in result.friction:
                if event.type == "hesitation" and event.step in covered_steps:
                    continue  # already explained by a specific problem
                if event.type == "abandonment" and cause is not None:
                    continue
                path = "" if event.type in {"jargon", "excess_steps"} else clean_path(event.path)
                element = "" if event.type in {"keyboard_trap", "hesitation", "abandonment", "dead_end",
                                               "excess_steps", "blocking_dialog"} else event.element
                accessible = event.type.startswith("keyboard") or event.type in {"missing_label", "small_text",
                                                                               "small_target"}
                measured = event.type in {"small_text", "small_target", "long_form", "slow_response"}
                group = self._friction_group(groups, event.type, path, element,
                                             "keyboard" if event.type.startswith("keyboard")
                                             else "measured" if measured else "persona",
                                             "accessibility" if accessible else "friction")
                step = steps.get(event.step)
                group.description = group.description or event.detail
                group.add(Evidence(persona=result.persona_id, test_case_id=result.test_case_id, step=event.step,
                                   path=clean_path(event.path), screenshot=step.screenshot if step else None,
                                   note=(step.observation if step else event.detail)),
                          step.confusion if step else None)
                if event is cause or (abandoned and event.type == "abandonment"):
                    group.blocking = True

    @staticmethod
    def _merge_overlaps(groups: dict) -> None:
        """A persona and an axe rule can report the same defect; keep ONE finding (the axe fact)."""
        for key, group in list(groups.items()):
            if group.issue_type != "missing_label":
                continue
            target = next((g for g in groups.values() if g.source == "axe"
                           and g.issue_type in {"label", "select-name"} and group.path in g.paths), None)
            if target is None:
                continue
            target.personas |= group.personas
            target.confusion += group.confusion
            target.blocking = target.blocking or group.blocking
            for evidence_key, evidence in group.evidence.items():
                if evidence.persona:
                    target.evidence[evidence_key] = evidence
            del groups[key]

    # ---- scoring --------------------------------------------------------
    def _build(self, groups: dict, total_personas: int, results: list[TestResult]) -> list[Finding]:
        findings = []
        for group in groups.values():
            average = sum(group.confusion) / len(group.confusion) if group.confusion else 0
            score, breakdown = score_finding(len(group.personas), total_personas, group.blocking,
                                             group.wcag, average)
            if group.source == "axe":
                confidence = 0.95
            elif group.source == "measured":  # timing varies more than sizes and counts
                confidence = 0.6 if group.issue_type == "slow_response" else 0.85
            elif group.source == "keyboard":
                confidence = 0.85
            else:
                simulated = any(r.engine == "simulated" for r in results)
                confidence = min((0.55 if simulated else 0.65) + 0.1 * max(len(group.personas) - 1, 0), 0.9)
            title = group.title
            if group.element and group.source in {"persona", "measured"}:
                title = f"{title}: {group.element}"
            path = group.path or ", ".join(sorted(p for p in group.paths if p)[:4])
            findings.append(Finding(
                id="", title=title[:200], description=group.description or title, category=group.category,
                issue_type=group.issue_type, path=path, element=group.element, personas=sorted(group.personas),
                evidence=sorted(group.evidence.values(), key=lambda e: (not e.persona, e.persona))[:8],
                wcag=group.wcag, severity=severity_for(score), score=score, breakdown=breakdown,
                suggested_fix=group.fix, confidence=round(confidence, 2), source=group.source))
        findings.sort(key=lambda f: (-f.score, -f.confidence, f.title))
        for index, finding in enumerate(findings, 1):
            finding.id = f"F-{index:03d}"
        return findings

    async def _polish(self, run_id: str, findings: list[Finding]) -> None:
        """AI rewrites wording only. Scores, severity and evidence stay as computed in code."""
        listing = "\n".join(
            f"{f.id} [{f.issue_type}] {f.title} | pages: {f.path} | element: {f.element} | {f.description} | "
            f"persona notes: {[e.note for e in f.evidence if e.persona][:3]}" for f in findings[:25])
        try:
            reply = await self._llm.complete_json(
                system="You are a UX lead writing a findings report in plain English. Do not invent facts.",
                user=f"For each finding, write a title, a 1-2 sentence description and a concrete fix.\n{listing}",
                schema=_Rewrites)
        except LLMError as exc:
            self.report(run_id, f"AI wording unavailable, keeping standard wording: {exc.message}", "warning")
            return
        by_id = {r.id: r for r in reply.findings}
        for finding in findings:
            if rewrite := by_id.get(finding.id):
                finding.title = rewrite.title[:200]
                finding.description = rewrite.description
                finding.suggested_fix = rewrite.suggested_fix
