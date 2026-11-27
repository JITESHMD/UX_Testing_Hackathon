"""Business operations on runs; manages background pipeline tasks."""

from __future__ import annotations

import asyncio
import logging
import secrets
from datetime import datetime, timezone
from typing import Awaitable, Callable

from app.agents.base import RunReporter
from app.agents.orchestrator import Orchestrator
from app.core.exceptions import AppError, InvalidStateError, NotFoundError, ValidationFailed
from app.core.logging import log_context
from app.repositories.run_repository import RunRepository
from app.schemas.common import RunStatus, utc_now
from app.schemas.finding import AuditEvent, Finding, ReviewRequest
from app.schemas.persona import Persona
from app.schemas.run import CreateRunRequest, ExecuteRequest, RunDetail, RunSummary
from app.schemas.testcase import TestCase
from app.services.llm import LLMClient
from app.services.storage import ArtifactStore
from app.services.url_guard import UrlGuard
from app.services.vault import SecretVault
from config.settings import Settings

log = logging.getLogger(__name__)

STATUS_FOR_ACTION = {"ACCEPT": "accepted", "EDIT": "edited", "DISMISS": "dismissed", "RESET": "pending"}


class RunService:
    def __init__(self, settings: Settings, repository: RunRepository, reporter: RunReporter,
                 orchestrator: Orchestrator, guard: UrlGuard, llm: LLMClient, personas: dict[str, Persona],
                 vault: SecretVault, store: ArtifactStore) -> None:
        self._settings = settings
        self._repo = repository
        self._reporter = reporter
        self._orchestrator = orchestrator
        self._guard = guard
        self._llm = llm
        self._vault = vault
        self._store = store
        self.personas = personas
        self._tasks: dict[str, asyncio.Task] = {}
        self._pipeline_lock = asyncio.Lock()  # one pipeline at a time keeps the machine responsive

    # ---- lifecycle ------------------------------------------------------
    def create(self, request: CreateRunRequest) -> RunSummary:
        url = self._guard.validate_target(str(request.url))
        if self._settings.effective_llm_mode == "live" and not self._settings.model_chain:
            raise ValidationFailed("LLM_MODE=live but no model with an API key is configured in config/.env.")
        run_id = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{secrets.token_hex(4)}"
        engine = "live" if self._llm.available else "simulated"
        model = next(iter(self._llm.usable_models()), None) if engine == "live" else None
        password = request.site_password.get_secret_value()
        if bool(request.site_username) != bool(password):
            raise ValidationFailed("Enter both the website username and password, or neither.")
        options = request.model_dump(mode="json", exclude={"url", "test_data", "site_username", "site_password"})
        # Credentials and test data are only ever stored encrypted.
        options["secrets"] = self._vault.seal({"username": request.site_username, "password": password,
                                               "test_data": request.test_data})
        options["test_data_keys"] = sorted(request.test_data)
        # Permissions come from the backend configuration. They are saved with the run as a record.
        options["explore_forms"] = self._settings.crawl_fill_forms
        options["allow_transactions"] = self._settings.crawl_allow_transactions
        options["allow_destructive"] = self._settings.test_allow_destructive
        options["has_site_login"] = bool(password)
        self._repo.create(run_id, url, engine, model, options)
        self._start(run_id, self._orchestrator.discover)
        return self._repo.get(run_id)

    def execute(self, run_id: str, request: ExecuteRequest) -> RunSummary:
        run = self._repo.get(run_id)
        if run.status.is_active:
            raise InvalidStateError("This run is still in progress.")
        cases = self._repo.get_test_cases(run_id)
        if not cases:
            raise InvalidStateError("This run has no test cases.")
        if self._repo.get_audit(run_id):
            raise InvalidStateError("Findings in this run were already reviewed. Start a new run so the "
                                    "audit history stays accurate.")
        if unknown := set(request.persona_ids) - set(self.personas):
            raise ValidationFailed(f"Unknown persona(s): {', '.join(sorted(unknown))}")
        if unknown := set(request.test_case_ids) - {c.id for c in cases}:
            raise ValidationFailed(f"Unknown test case(s): {', '.join(sorted(unknown))}")
        self._use_current_engine(run_id)
        for case in cases:  # pressing Run is the approval of the selected cases
            case.approved = case.id in request.test_case_ids
        self._repo.save_test_cases(run_id, cases)
        selected = list(dict.fromkeys(request.persona_ids))
        kept = [r for r in self._repo.get_results(run_id)
                if request.keep_other_results and r.persona_id in self.personas and r.persona_id not in selected]
        involved = {r.persona_id for r in kept} | set(selected)
        self._repo.save_results(run_id, kept)
        self._repo.save_findings(run_id, [])  # findings are recalculated from all remaining results
        self._repo.update_options(run_id, persona_ids=[i for i in self.personas if i in involved],
                                  run_persona_ids=selected)
        self._repo.set_status(run_id, RunStatus.QUEUED)
        self._reporter.emit(run_id, "approval", f"Approved: {', '.join(request.test_case_ids)}")
        self._start(run_id, self._orchestrator.execute)
        return self._repo.get(run_id)

    def _resumable(self, run_id: str, status: RunStatus) -> bool:
        # Reviewed findings are never recalculated, so the audit history stays accurate.
        return status in {RunStatus.FAILED, RunStatus.CANCELLED} and not self._repo.get_audit(run_id)

    def resume(self, run_id: str) -> RunSummary:
        """Continue a failed, stopped or interrupted run from its first unfinished stage."""
        run = self._repo.get(run_id)
        if run_id in self._tasks or not self._resumable(run_id, run.status):
            raise InvalidStateError("Only a stopped or failed run without reviewed findings can be resumed.")
        self._use_current_engine(run_id)
        self._repo.set_status(run_id, RunStatus.QUEUED)
        self._start(run_id, self._orchestrator.resume)
        return self._repo.get(run_id)

    def _use_current_engine(self, run_id: str) -> None:
        """The model settings may have changed since the crawl; the run must show what is really used."""
        engine = "live" if self._llm.available else "simulated"
        model = next(iter(self._llm.usable_models()), None) if engine == "live" else None
        self._repo.set_engine(run_id, engine, model)

    def _start(self, run_id: str, pipeline: Callable[[str], Awaitable[None]]) -> None:
        async def job() -> None:
            with log_context(run_id=run_id):
                try:
                    if self._pipeline_lock.locked():
                        self._reporter.emit(run_id, "orchestrator", "Waiting for another run to finish")
                    async with self._pipeline_lock:
                        requests, tokens = self._llm.request_count, self._llm.token_count
                        try:
                            await pipeline(run_id)
                        finally:  # pipelines run one at a time, so the difference belongs to this run
                            self._record_usage(run_id, self._llm.request_count - requests,
                                               self._llm.token_count - tokens)
                except asyncio.CancelledError:
                    self._repo.set_status(run_id, RunStatus.CANCELLED)
                    self._reporter.emit(run_id, "orchestrator", "Run cancelled", "warning")
                except AppError as exc:
                    log.error("Run failed: %s %s", exc.message, exc.details or "")
                    self._fail(run_id, exc.message)
                except Exception as exc:
                    log.exception("Run failed unexpectedly")
                    self._fail(run_id, f"Unexpected error ({type(exc).__name__}). See logs/error.log.")
                finally:
                    if self._tasks.get(run_id) is asyncio.current_task():
                        del self._tasks[run_id]

        self._tasks[run_id] = asyncio.create_task(job(), name=f"run-{run_id}")

    def _record_usage(self, run_id: str, requests: int, tokens: int) -> None:
        usage = self._repo.options(run_id).get("usage", {})
        self._repo.update_options(run_id, usage={"ai_requests": usage.get("ai_requests", 0) + requests,
                                                 "ai_tokens": usage.get("ai_tokens", 0) + tokens})

    def _fail(self, run_id: str, message: str) -> None:
        self._repo.set_status(run_id, RunStatus.FAILED, message)
        self._reporter.emit(run_id, "orchestrator", f"Run failed: {message}", "error")

    def cancel(self, run_id: str) -> RunSummary:
        self._repo.get(run_id)
        task = self._tasks.get(run_id)
        if task is None:
            raise InvalidStateError("This run is not in progress.")
        task.cancel()
        return self._repo.get(run_id)

    def delete(self, run_id: str) -> None:
        run = self._repo.get(run_id)
        if run.status.is_active or run_id in self._tasks:
            raise InvalidStateError("This run is still working. Stop it before deleting it.")
        self._repo.delete(run_id)
        try:
            self._store.delete_run(run_id)
        except OSError as exc:  # the record is gone; leftover files only take up space
            log.warning("Run %s was deleted, but its screenshots could not be removed: %s", run_id, exc)
        log.info("Run %s deleted", run_id)

    async def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)

    # ---- reads ----------------------------------------------------------
    def list(self) -> list[RunSummary]:
        return self._repo.list()

    def summary(self, run_id: str) -> RunSummary:
        return self._repo.get(run_id)

    def detail(self, run_id: str) -> RunDetail:
        summary = self._repo.get(run_id)
        options = self._repo.options(run_id)
        resume_from, resume_note = "", ""
        if self._resumable(run_id, summary.status):
            stage, resume_note = self._orchestrator.resume_point(run_id)
            resume_from = stage.value
        return RunDetail(
            resume_from=resume_from, resume_note=resume_note,
            **summary.model_dump(), test_data_keys=options.get("test_data_keys", []),
            has_site_login=options.get("has_site_login", False),
            persona_ids=options.get("persona_ids", []),
            active_persona_ids=options.get("run_persona_ids") or options.get("persona_ids", []), scan=self._repo.get_scan(run_id),
            document=self._repo.get_document(run_id), test_cases=self._repo.get_test_cases(run_id),
            results=self._repo.get_results(run_id), findings=self._repo.get_findings(run_id),
            audit=self._repo.get_audit(run_id))

    def events(self, run_id: str, after: int):
        return self._repo.events_after(run_id, after)

    # ---- test case editing and review -----------------------------------
    def update_test_cases(self, run_id: str, cases: list[TestCase]) -> list[TestCase]:
        run = self._repo.get(run_id)
        if run.status.is_active:
            raise InvalidStateError("Test cases cannot be changed while the run is in progress.")
        if len({c.id for c in cases}) != len(cases):
            raise ValidationFailed("Test case ids must be unique.")
        for case in cases:
            if not re_safe_id(case.id):
                raise ValidationFailed(f"Invalid test case id '{case.id}'. Use letters, digits and dashes.")
            if not self._guard.same_origin(case.start_url, run.url):
                raise ValidationFailed(f"{case.id}: start URL must be on the tested website.")
        self._repo.save_test_cases(run_id, cases)
        self._reporter.emit(run_id, "approval", f"Test cases updated by reviewer ({len(cases)} total)")
        return cases

    def review(self, run_id: str, finding_id: str, request: ReviewRequest) -> Finding:
        findings = self._repo.get_findings(run_id)
        finding = next((f for f in findings if f.id == finding_id), None)
        if finding is None:
            raise NotFoundError(f"Finding '{finding_id}' was not found.")
        if request.action == "DISMISS" and not request.reason.strip():
            raise ValidationFailed("Please give a reason for dismissing a finding.")

        def event(field: str, before: str, after: str) -> AuditEvent:
            return AuditEvent(ts=utc_now(), actor=request.actor, finding_id=finding_id, action=request.action,
                              field=field, before=before, after=after, reason=request.reason)

        events = []
        if request.action == "EDIT":
            for name in ("title", "severity", "suggested_fix"):
                new = getattr(request, name)
                if new is not None and new != getattr(finding, name):
                    events.append(event(name, str(getattr(finding, name)), str(new)))
                    setattr(finding, name, new)
            if not events:
                raise ValidationFailed("Nothing was changed.")
        status = STATUS_FOR_ACTION[request.action]
        if request.action != "EDIT":
            events.append(event("status", finding.status, status))
        finding.status = status
        self._repo.save_review(run_id, findings, events)
        self._reporter.emit(run_id, "review", f"{request.actor}: {request.action} {finding_id}")
        return finding


def re_safe_id(value: str) -> bool:
    """Ids are used in folder names, so allow only safe characters."""
    return bool(value) and all(c.isalnum() or c in "-_" for c in value)
