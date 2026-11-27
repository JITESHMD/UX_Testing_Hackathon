"""LangGraph pipelines.

Two graphs with a human approval gate between them:
  discovery:  scan -> document -> generate_tests   (then waits for approval)
  execution:  execute -> analyze
All state is saved in SQLite after every node, so approval survives a restart.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.analyst import AnalystAgent
from app.agents.base import RunReporter
from app.agents.documenter import DocumenterAgent
from app.agents.executor import ExecutorAgent
from app.agents.scanner import ScannerAgent
from app.agents.test_generator import TestGeneratorAgent
from app.repositories.run_repository import RunRepository
from app.schemas.common import RunStatus
from app.schemas.execution import TestResult
from app.schemas.persona import Persona
from app.services.vault import SecretVault
from config.settings import Settings


class PipelineState(TypedDict):
    run_id: str


class Orchestrator:
    def __init__(self, settings: Settings, repository: RunRepository, reporter: RunReporter,
                 scanner: ScannerAgent, documenter: DocumenterAgent, generator: TestGeneratorAgent,
                 executor: ExecutorAgent, analyst: AnalystAgent, personas: dict[str, Persona],
                 vault: SecretVault) -> None:
        self._settings = settings
        self._repo = repository
        self._reporter = reporter
        self._scanner = scanner
        self._documenter = documenter
        self._generator = generator
        self._executor = executor
        self._analyst = analyst
        self._personas = personas
        self._vault = vault
        self._discovery = self._graph([("scan", self._scan), ("document", self._document),
                                       ("generate_tests", self._generate)])
        self._execution = self._graph([("execute", self._execute), ("analyze", self._analyze)])

    @staticmethod
    def _graph(nodes):
        graph = StateGraph(PipelineState)
        previous = START
        for name, function in nodes:
            graph.add_node(name, function)
            graph.add_edge(previous, name)
            previous = name
        graph.add_edge(previous, END)
        return graph.compile()

    async def discover(self, run_id: str) -> None:
        await self._discovery.ainvoke({"run_id": run_id})
        self._repo.set_status(run_id, RunStatus.AWAITING_APPROVAL)

    async def execute(self, run_id: str) -> None:
        await self._execution.ainvoke({"run_id": run_id})
        self._repo.set_status(run_id, RunStatus.COMPLETED)
        self._reporter.emit(run_id, "orchestrator", "Run completed")

    # ---- resume -----------------------------------------------------------
    def _pending(self, run_id: str) -> tuple[list[str], int, int]:
        """(personas still known, tests still to run, tests already finished) for the latest execution."""
        options = self._repo.options(run_id)
        ids = [i for i in (options.get("run_persona_ids") or options.get("persona_ids") or []) if i in self._personas]
        cases = [c.id for c in self._repo.get_test_cases(run_id) if c.approved]
        done = {(r.test_case_id, r.persona_id) for r in self._repo.get_results(run_id)}
        wanted = [(case, persona) for persona in ids for case in cases]
        remaining = sum(pair not in done for pair in wanted)
        return ids, remaining, len(wanted) - remaining

    def resume_point(self, run_id: str) -> tuple[RunStatus, str]:
        """The first stage whose output is not saved, and what resuming will do."""
        if self._repo.get_scan(run_id) is None:
            return RunStatus.SCANNING, "The crawl was not finished, so it starts again from the first screen."
        if self._repo.get_document(run_id) is None:
            return RunStatus.DOCUMENTING, "The saved crawl is reused."
        if not self._repo.get_test_cases(run_id):
            return RunStatus.GENERATING, "The saved crawl and document are reused."
        ids, remaining, finished = self._pending(run_id)
        if not ids or not (remaining or finished):
            return RunStatus.AWAITING_APPROVAL, "The test cases are saved. Approve them to run the personas."
        if remaining:
            return RunStatus.EXECUTING, (f"{finished} finished test(s) are kept; {remaining} will run. "
                                         "A test that was interrupted starts again.")
        return RunStatus.ANALYZING, f"All {finished} test result(s) are kept; only the findings are recalculated."

    async def resume(self, run_id: str) -> None:
        stage, _ = self.resume_point(run_id)
        self._reporter.emit(run_id, "orchestrator", f"Resuming at: {stage.value.replace('_', ' ')}")
        state: PipelineState = {"run_id": run_id}
        discovery = [(RunStatus.SCANNING, self._scan), (RunStatus.DOCUMENTING, self._document),
                     (RunStatus.GENERATING, self._generate)]
        names = [name for name, _ in discovery]
        if stage in names:
            for _, node in discovery[names.index(stage):]:
                await node(state)
        if stage in names or stage == RunStatus.AWAITING_APPROVAL:
            self._repo.set_status(run_id, RunStatus.AWAITING_APPROVAL)
            return
        if stage == RunStatus.EXECUTING:
            await self._execute(state)
        await self._analyze(state)
        self._repo.set_status(run_id, RunStatus.COMPLETED)
        self._reporter.emit(run_id, "orchestrator", "Run completed")

    # ---- nodes ----------------------------------------------------------
    async def _scan(self, state: PipelineState) -> PipelineState:
        run_id = state["run_id"]
        self._repo.set_status(run_id, RunStatus.SCANNING)
        options = self._repo.options(run_id)
        secrets = self._vault.open(options.get("secrets", ""))
        scan = await self._scanner.run(
            run_id, self._repo.get(run_id).url, options.get("max_pages") or self._settings.max_pages,
            test_data=secrets.get("test_data", {}), username=secrets.get("username", ""),
            password=secrets.get("password", ""), explore_forms=options.get("explore_forms", True),
            allow_transactions=options.get("allow_transactions", False))
        self._repo.save_scan(run_id, scan)
        return state

    async def _document(self, state: PipelineState) -> PipelineState:
        run_id = state["run_id"]
        self._repo.set_status(run_id, RunStatus.DOCUMENTING)
        self._repo.save_document(run_id, await self._documenter.run(run_id, self._repo.get_scan(run_id)))
        return state

    async def _generate(self, state: PipelineState) -> PipelineState:
        run_id = state["run_id"]
        self._repo.set_status(run_id, RunStatus.GENERATING)
        options = self._repo.options(run_id)
        cases = await self._generator.run(
            run_id, self._repo.get_scan(run_id), self._repo.get_document(run_id), goal=options.get("goal", ""),
            success_text=options.get("success_text", ""), limit=self._settings.max_test_cases,
            has_login=bool(self._vault.open(options.get("secrets", "")).get("password")))
        self._repo.save_test_cases(run_id, cases)
        return state

    async def _execute(self, state: PipelineState) -> PipelineState:
        run_id = state["run_id"]
        self._repo.set_status(run_id, RunStatus.EXECUTING)
        options = self._repo.options(run_id)
        cases = [c for c in self._repo.get_test_cases(run_id) if c.approved]
        personas = [self._personas[i] for i in options.get("run_persona_ids") or options["persona_ids"]
                    if i in self._personas]
        # Results already saved: other personas, or tests finished before the run was interrupted.
        earlier = self._repo.get_results(run_id)
        done = {(r.test_case_id, r.persona_id) for r in earlier}
        self._reporter.emit(run_id, "orchestrator",
                            f"Running {len(cases)} test(s) with {len(personas)} persona(s)")
        collected: list[TestResult] = list(earlier)

        def on_result(result: TestResult) -> None:  # lets the UI show results as they arrive
            collected.append(result)
            self._repo.save_results(run_id, collected)

        secrets = self._vault.open(options.get("secrets", ""))
        credentials = (secrets["username"], secrets["password"]) if secrets.get("password") else None
        data = dict(secrets.get("test_data", {}))
        if credentials:
            data.update(username=credentials[0], password=credentials[1])
        results = await self._executor.run(
            run_id, self._repo.get(run_id).url, cases, personas, data,
            options.get("allow_destructive", False), on_result, credentials=credentials, skip=done)
        results = earlier + results
        order = {persona_id: position for position, persona_id in enumerate(self._personas)}
        results.sort(key=lambda r: (r.test_case_id, order.get(r.persona_id, len(order))))
        self._repo.save_results(run_id, results)
        run = self._repo.get(run_id)
        engines = {r.engine for r in results}
        if engines >= {"ai", "simulated"}:
            self._repo.set_engine(run_id, "mixed", run.model)
        elif engines == {"simulated"} and run.engine == "live":
            self._repo.set_engine(run_id, "simulated", None)
        return state

    async def _analyze(self, state: PipelineState) -> PipelineState:
        run_id = state["run_id"]
        self._repo.set_status(run_id, RunStatus.ANALYZING)
        findings = await self._analyst.run(run_id, self._repo.get_scan(run_id), self._repo.get_results(run_id),
                                           self._repo.options(run_id)["persona_ids"])
        self._repo.save_findings(run_id, findings)
        return state
