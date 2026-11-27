"""Executor agent: each persona runs each approved test in a fresh browser."""

from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import urlsplit

from app.agents.actors import ActorContext, LLMActor, PersonaActor, SimulatedActor
from app.agents.base import BaseAgent, RunReporter
from app.core.exceptions import AppError, BrowserError, LLMError
from app.services.site_login import find_login_form, perform_login
from app.core.logging import log_context
from app.schemas.common import Verdict, utc_now
from app.schemas.execution import (AgentAction, Decision, FrictionEvent, PageAudit, StepRecord, TestResult)
from app.schemas.persona import Persona
from app.schemas.scan import PageState, UIElement
from app.schemas.testcase import TestCase
from app.services.accessibility import AccessibilityAuditor
from app.services.browser import BrowserSession
from app.services.friction import FrictionDetector
from app.services.llm import PROMPT_VERSION, LLMClient
from app.services.mcp_client import MCPSessionFactory
from app.services.persona_checks import measure
from app.services.storage import ArtifactStore
from app.services.url_guard import UrlGuard, path_of
from app.services.verifier import Verifier
from config.settings import Settings

DESTRUCTIVE = re.compile(r"delete|deactivate|close (my )?account|unsubscribe|cancel (my )?(subscription|order)|erase", re.I)
FAILURE_RESULTS = {"error_shown", "no_change", "unreachable_by_keyboard", "keyboard_trap",
                   "action_failed", "blocked_external", "blocked_destructive"}


def view_signature(state: PageState) -> str:
    return f"{state.url}|{state.dialog_open}|{'|'.join(state.headings[:4])}"


def change_signature(state: PageState) -> str:
    controls = ";".join(f"{e.uid}:{e.value}:{e.checked}" for e in state.elements)
    return f"{view_signature(state)}|{state.alerts}|{controls}|{state.text[:600]}"


class _Attempt:
    """Mutable state of one persona running one test."""

    def __init__(self) -> None:
        self.steps: list[StepRecord] = []
        self.signatures: list[str] = []
        self.notes: list[FrictionEvent] = []
        self.audits: list[PageAudit] = []
        self.audited: set[str] = set()
        self.failures: dict[str, int] = {}
        self.history: list[str] = []
        self.last_result = "start"
        self.outcome = "step_limit"
        self.stop_reason = ""
        self.measured: set[tuple[str, str, str]] = set()


class ExecutorAgent(BaseAgent):
    name = "executor"

    def __init__(self, reporter: RunReporter, settings: Settings, factory: MCPSessionFactory, guard: UrlGuard,
                 auditor: AccessibilityAuditor, store: ArtifactStore, llm: LLMClient) -> None:
        super().__init__(reporter)
        self._settings = settings
        self._factory = factory
        self._guard = guard
        self._auditor = auditor
        self._store = store
        self._llm = llm
        self._verifier = Verifier()
        self._friction = FrictionDetector()

    async def run(self, run_id: str, base_url: str, cases: list[TestCase], personas: list[Persona],
                  test_data: dict[str, str], allow_destructive: bool, on_result,
                  credentials: tuple[str, str] | None = None,
                  skip: set[tuple[str, str]] | None = None) -> list[TestResult]:
        limit = asyncio.Semaphore(self._settings.max_parallel_personas)

        async def run_persona(persona: Persona) -> list[TestResult]:
            async with limit:
                results = []
                with log_context(persona=persona.id):
                    for case in cases:
                        if (case.id, persona.id) in (skip or set()):
                            continue  # finished before the run was interrupted
                        result = await self._run_case(run_id, base_url, case, persona, test_data, allow_destructive,
                                                      credentials)
                        if result.outcome == "ai_unavailable":
                            self.report(run_id, f"AI is unavailable. Running {case.id} again with the rule-based "
                                                "persona (no AI).", "warning")
                            result = await self._run_case(run_id, base_url, case, persona, test_data,
                                                          allow_destructive, credentials, use_rules=True)
                            result.reason = f"[Rules, not AI: the AI model was unavailable] {result.reason}"
                        results.append(result)
                        on_result(result)
                return results

        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(run_persona(p)) for p in personas]
        return [result for task in tasks for result in task.result()]

    def _make_actor(self, persona: Persona, case: TestCase, data: dict[str, str],
                    use_rules: bool = False) -> PersonaActor:
        if self._llm.available and not use_rules:
            return LLMActor(persona, case, data, self._llm)
        return SimulatedActor(persona, case, data)

    async def _run_case(self, run_id: str, base_url: str, case: TestCase, persona: Persona,
                        test_data: dict[str, str], allow_destructive: bool,
                        credentials: tuple[str, str] | None = None, use_rules: bool = False) -> TestResult:
        who = persona.name.split(",")[0]
        self.report(run_id, f"{who} started {case.id}: {case.title}")
        actor = self._make_actor(persona, case, test_data, use_rules)
        started = time.monotonic()
        result = TestResult(test_case_id=case.id, test_title=case.title, persona_id=persona.id,
                            persona_name=persona.name, verdict=Verdict.BLOCKED, reason="", engine=actor.engine,
                            prompt_version=PROMPT_VERSION if actor.engine == "ai" else "", started_at=utc_now())
        attempt = _Attempt()
        try:
            async with self._factory.session() as mcp:
                browser = BrowserSession(mcp, self._guard, base_url)
                try:
                    # Browser zoom is emulated the way browsers do it: fewer CSS pixels, same screen.
                    await browser.resize(round(self._settings.viewport_width / persona.zoom),
                                         round(self._settings.viewport_height / persona.zoom))
                    if credentials and case.requires_login:
                        await self._sign_in(browser, base_url, credentials)
                    await browser.navigate(case.start_url)
                    await self._steps(run_id, browser, actor, case, persona, attempt, allow_destructive)
                except AppError as exc:
                    attempt.outcome = "ai_unavailable" if isinstance(exc, LLMError) else "error"
                    attempt.stop_reason = exc.message
                    self.report(run_id, f"{who} {case.id} stopped by an agent error: {exc.message}", "error")
                await self._conclude(run_id, browser, case, persona, attempt, result)
        except AppError as exc:
            result.verdict, result.outcome, result.reason = Verdict.BLOCKED, "error", f"Agent error: {exc.message}"
        except Exception as exc:  # one broken attempt must not stop the other personas
            self.log.exception("Unexpected error in %s", case.id)
            result.verdict, result.outcome = Verdict.BLOCKED, "error"
            result.reason = f"Unexpected agent error ({type(exc).__name__}). See logs/error.log."

        result.steps, result.audits = attempt.steps, attempt.audits
        detected = self._friction.detect(attempt.steps, attempt.signatures, case_type=case.type,
                                         abandoned=attempt.outcome == "abandoned",
                                         step_limit=persona.max_journey_steps)
        # Scripted checks (empty form, navigation) are not user struggles.
        result.friction = attempt.notes + (detected if case.type == "journey" or attempt.outcome == "abandoned" else [])
        for record in result.steps:
            record.friction = sorted(set(record.friction) | {f.type for f in result.friction if f.step == record.step})
        result.duration_ms = int((time.monotonic() - started) * 1000)
        result.model = self._llm.last_model if actor.engine == "ai" else None
        self.report(run_id, f"{who} {case.id}: {result.verdict.value.upper()} - {result.reason}",
                    "info" if result.verdict == Verdict.PASS else "warning")
        return result

    async def _sign_in(self, browser: BrowserSession, base_url: str, credentials: tuple[str, str]) -> None:
        """A precondition, done by the agent (not the persona). Failure means the test is Blocked."""
        await browser.navigate(base_url)
        state = await browser.state()
        if find_login_form(state) is None:
            return
        info, _ = await perform_login(browser, state, *credentials)
        if not info.success:
            raise BrowserError(f"Could not sign in to the website before the test: {info.message}")

    async def _steps(self, run_id, browser: BrowserSession, actor: PersonaActor, case: TestCase,
                     persona: Persona, attempt: _Attempt, allow_destructive: bool) -> None:
        for number in range(1, self._settings.max_steps + 1):
            state = await browser.state()
            if case.type == "journey" and number > 1 and case.assertions:
                checks = await self._verifier.verify(browser, state, case.assertions)
                if all(c.passed for c in checks):
                    attempt.outcome = "completed"
                    return
            shot_bytes = await browser.screenshot()
            shot = self._store.save_screenshot(run_id, f"exec/{case.id}/{persona.id}/step_{number:02d}", shot_bytes)
            violations = await self._audit_once(run_id, browser, state, number, shot, attempt)

            decision = await actor.decide(ActorContext(state=state, screenshot=shot_bytes, step=number,
                                                       last_result=attempt.last_result, history=attempt.history))
            element = next((e for e in state.elements if e.uid == decision.action.uid), None)
            record = StepRecord(
                step=number, url=state.url, path=path_of(state.url), screenshot=shot,
                observation=decision.observation, confusion=decision.confusion, action=decision.action.type,
                target=element.label if element else "", value=actor.mask(actor.resolve_value(decision.action.value)),
                dwell_ms=self._estimate_dwell(state, persona, decision.confusion), a11y_violations=violations,
                friction=[n.type for n in decision.friction], timestamp=utc_now())
            # Measured facts about this screen and control, reported once each.
            for note in measure(persona, state, element):
                key = (note.type, record.path, note.target)
                if key not in attempt.measured:
                    attempt.measured.add(key)
                    decision.friction.append(note)
                    record.friction.append(note.type)
            attempt.steps.append(record)
            attempt.signatures.append(view_signature(state))
            for note in decision.friction:
                attempt.notes.append(FrictionEvent(type=note.type, step=number, path=record.path,
                                                   element=note.target, detail=note.detail))

            if decision.action.type == "done":
                attempt.outcome, record.result = "completed", "done"
                return
            gave_up = decision.would_abandon or decision.action.type == "abandon"
            # Giving up right after the AGENT failed to perform an action is not evidence of a UX defect.
            agent_failed = gave_up and attempt.last_result == "action_failed"
            if decision.stuck or agent_failed:
                attempt.outcome, record.result = "stuck", "stuck"
                attempt.stop_reason = decision.observation
                return
            if gave_up:
                attempt.outcome, record.result = "abandoned", "abandoned"
                attempt.stop_reason = decision.observation
                return

            record.result, extra_tabs = await self._perform(browser, actor, state, element, decision,
                                                            persona, attempt, record, allow_destructive)
            record.dwell_ms += extra_tabs * 400
            attempt.last_result = record.result
            attempt.history.append(f"step {number}: {record.action} '{record.target}' -> {record.result}")
            self.report(run_id, f"{persona.name.split(',')[0]} {case.id} step {number}: "
                                f"{record.action} '{record.target or record.value}' -> {record.result}")

            if actor.script_finished:
                attempt.outcome = "completed"
                return
            if self._patience_exhausted(persona, attempt, decision, record, state):
                attempt.outcome = "abandoned"
                attempt.stop_reason = (f"'{record.target or record.action}' failed {persona.patience} time(s) "
                                       f"({record.result.replace('_', ' ')}).")
                return

    async def _audit_once(self, run_id, browser, state, number, shot, attempt) -> list[str]:
        key = view_signature(state)
        if key not in attempt.audited:
            attempt.audited.add(key)
            try:
                violations = await self._auditor.run_axe(browser)
            except BrowserError as exc:
                self.report(run_id, f"Accessibility rules did not run: {exc.message}", "warning")
                violations = []
            attempt.audits.append(PageAudit(path=path_of(state.url), step=number, screenshot=shot,
                                            violations=violations))
        path = path_of(state.url)
        return sorted({v.rule_id for a in attempt.audits if a.path == path for v in a.violations})

    @staticmethod
    def _estimate_dwell(state: PageState, persona: Persona, confusion: int) -> int:
        """Estimated human reading time (not the agent's own speed)."""
        words = min(len(state.text.split()), 150)
        return int(words / persona.reading_wpm * 60_000 / 3 * (1 + (confusion - 1) * 0.35)) + 800

    async def _perform(self, browser: BrowserSession, actor: PersonaActor, state: PageState,
                       element: UIElement | None, decision: Decision, persona: Persona, attempt: _Attempt,
                       record: StepRecord, allow_destructive: bool) -> tuple[str, int]:
        action: AgentAction = decision.action
        # Models often "select" or "fill" a radio button or checkbox; a user would simply click it.
        if element is not None and action.type in {"select", "fill"} and element.type in {"radio", "checkbox"}:
            action.type = record.action = "click"
        before = change_signature(state)
        tabs = 0
        if action.type == "wait":
            return "hesitated", 0
        if action.type in {"click", "fill", "select"}:
            if element is None:
                return "action_failed", 0
            if not allow_destructive and action.type == "click" and DESTRUCTIVE.search(element.label):
                return "blocked_destructive", 0
        use_keyboard = persona.input_mode in {"keyboard", "mixed"}
        elapsed_ms = 0.0
        try:
            if action.type in {"click", "fill", "select"} and use_keyboard:
                reached, tabs, trapped = await browser.tab_to(element.uid, len(state.elements) + 12)
                if not reached:
                    kind = "keyboard_trap" if trapped else "unreachable_by_keyboard"
                    attempt.notes.append(FrictionEvent(
                        type="keyboard_trap" if trapped else "keyboard_unreachable", step=record.step,
                        path=record.path, element="" if trapped else element.label,
                        detail=("Keyboard focus is stuck and cannot leave a group of controls." if trapped
                                else f"'{element.label}' cannot be reached with the Tab key.")))
                    if persona.input_mode == "keyboard":
                        return kind, tabs
                    use_keyboard = False  # a power user gives up on Tab and reaches for the mouse
            started = time.monotonic()
            if action.type == "click":
                if use_keyboard:
                    await browser.press("Space" if element.type in {"checkbox", "radio"} else "Enter")
                else:
                    await browser.click(element)
            elif action.type == "fill":
                await browser.type_text(element, actor.resolve_value(action.value))
            elif action.type == "select":
                await browser.select(element, actor.resolve_value(action.value))
            elif action.type == "press":
                key = action.value if re.fullmatch(r"[A-Za-z0-9]{1,20}", action.value) else "Escape"
                await browser.press(key)
            elif action.type == "scroll":
                await (browser.scroll_to(element) if element else browser.scroll_page())
            elif action.type == "back":
                await browser.back()
            elapsed_ms = (time.monotonic() - started) * 1000
            if persona.slow_response_ms and action.type == "click" and elapsed_ms > persona.slow_response_ms:
                attempt.notes.append(FrictionEvent(
                    type="slow_response", step=record.step, path=record.path, element=element.label,
                    detail=f"'{element.label}' took {elapsed_ms / 1000:.1f}s to respond "
                           "(measured by the agent, including automation overhead)."))
                record.friction.append("slow_response")
            if await browser.enforce_origin():
                return "blocked_external", tabs
            after = await browser.state()
        except BrowserError as exc:
            self.log.warning("Action failed: %s", exc.message)
            return "action_failed", tabs

        if after.alerts and action.type in {"click", "press"}:
            return "error_shown", tabs
        if action.type in {"click", "press", "back"} and change_signature(after) == before:
            return "no_change", tabs
        return "ok", tabs

    @staticmethod
    def _patience_exhausted(persona, attempt, decision, record, state) -> bool:
        if record.result == "hesitated":
            # Hesitating costs patience only once per control.
            issue = f"hesitate:{record.path}:{decision.friction[-1].target if decision.friction else ''}"
        elif record.result in FAILURE_RESULTS:
            issue = f"{record.result}:{view_signature(state)}:{record.target}"
            if record.result in {"unreachable_by_keyboard", "keyboard_trap", "no_change"} and state.dialog_open:
                issue = f"dialog:{record.path}"
        else:
            return False
        attempt.failures[issue] = attempt.failures.get(issue, 0) + 1
        return attempt.failures[issue] >= persona.patience

    async def _conclude(self, run_id, browser: BrowserSession, case: TestCase, persona: Persona,
                        attempt: _Attempt, result: TestResult) -> None:
        """Collect final evidence and decide the verdict from code-checked assertions."""
        try:
            state = await browser.state()
            result.final_url = state.url
            result.final_screenshot = self._store.save_screenshot(
                run_id, f"exec/{case.id}/{persona.id}/final", await browser.screenshot())
            result.assertions = await self._verifier.verify(browser, state, case.assertions)
        except AppError as exc:
            attempt.stop_reason = attempt.stop_reason or exc.message
            attempt.outcome = "error"
        result.outcome = attempt.outcome
        passed = bool(result.assertions) and all(a.passed for a in result.assertions)
        failed = [a for a in result.assertions if not a.passed]

        if not case.assertions:
            result.verdict, result.reason = Verdict.BLOCKED, "The test case has no checks, so it cannot be judged."
        elif attempt.outcome in {"error", "ai_unavailable"}:
            result.verdict, result.reason = Verdict.BLOCKED, f"Agent error: {attempt.stop_reason}"
        elif passed and attempt.outcome == "completed":
            struggled = sum(1 for s in attempt.steps if s.confusion >= 4 or s.result in FAILURE_RESULTS)
            note = f" Struggled on {struggled} step(s)." if struggled and case.type == "journey" else ""
            result.verdict = Verdict.PASS
            result.reason = f"All {len(result.assertions)} check(s) passed after {len(attempt.steps)} step(s).{note}"
        elif attempt.outcome == "abandoned":
            result.verdict = Verdict.FAIL
            result.reason = f"Gave up at step {len(attempt.steps)}: {attempt.stop_reason}"
        elif attempt.outcome == "stuck":
            result.verdict = Verdict.BLOCKED
            result.reason = ("The agent could not find a next step. This is not proof of a UX defect; "
                             f"review the replay. ({attempt.stop_reason})")
        elif attempt.outcome == "step_limit":
            result.verdict = Verdict.FAIL
            result.reason = f"Did not reach the goal within {self._settings.max_steps} steps."
        else:
            detail = "; ".join(f"{a.kind} '{a.value}' -> {a.actual}" for a in failed)
            result.verdict, result.reason = Verdict.FAIL, f"Check failed: {detail}"[:600]
