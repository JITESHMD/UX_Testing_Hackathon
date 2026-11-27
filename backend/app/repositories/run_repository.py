"""All persistence for runs. No SQL appears outside this package."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import delete, select

from app.core.exceptions import NotFoundError
from app.core.logging import redact
from app.repositories.database import AuditRow, Database, DocumentRow, EventRow, RunRow
from app.schemas.common import RunStatus, utc_now
from app.schemas.execution import TestResult
from app.schemas.finding import AuditEvent, Finding
from app.schemas.run import RunEvent, RunSummary
from app.schemas.scan import AppDocument, ScanResult
from app.schemas.testcase import TestCase

M = TypeVar("M", bound=BaseModel)


class RunRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    # ---- runs -----------------------------------------------------------
    def create(self, run_id: str, url: str, engine: str, model: str | None, options: dict) -> None:
        now = utc_now()
        with self._db.session.begin() as session:
            session.add(RunRow(id=run_id, url=url, status=RunStatus.QUEUED, engine=engine,
                               model=model, options=options, created_at=now, updated_at=now))

    def _row(self, session, run_id: str) -> RunRow:
        row = session.get(RunRow, run_id)
        if row is None:
            raise NotFoundError(f"Run '{run_id}' was not found.")
        return row

    @staticmethod
    def _summary(row: RunRow) -> RunSummary:
        return RunSummary(id=row.id, url=row.url, project_name=row.options.get("project_name", ""),
                          goal=row.options.get("goal", ""), status=row.status,
                          engine=row.engine, model=row.model, error=row.error,
                          created_at=row.created_at, updated_at=row.updated_at)

    def get(self, run_id: str) -> RunSummary:
        with self._db.session() as session:
            return self._summary(self._row(session, run_id))

    def options(self, run_id: str) -> dict:
        with self._db.session() as session:
            return dict(self._row(session, run_id).options)

    def update_options(self, run_id: str, **changes) -> None:
        with self._db.session.begin() as session:
            row = self._row(session, run_id)
            row.options = {**row.options, **changes}

    def list(self, limit: int = 30) -> list[RunSummary]:
        with self._db.session() as session:
            query = select(RunRow).order_by(RunRow.created_at.desc()).limit(limit)
            return [self._summary(row) for row in session.scalars(query)]

    def set_status(self, run_id: str, status: RunStatus, error: str | None = None) -> None:
        with self._db.session.begin() as session:
            row = self._row(session, run_id)
            row.status = status
            row.error = redact(error) if error else None
            row.updated_at = utc_now()

    def set_engine(self, run_id: str, engine: str, model: str | None) -> None:
        with self._db.session.begin() as session:
            row = self._row(session, run_id)
            row.engine, row.model = engine, model

    def delete(self, run_id: str) -> None:
        """Remove the run and everything stored for it, in one transaction."""
        with self._db.session.begin() as session:
            row = self._row(session, run_id)
            for table in (DocumentRow, EventRow, AuditRow):
                session.execute(delete(table).where(table.run_id == run_id))
            session.delete(row)

    def fail_interrupted_runs(self) -> int:
        """Runs left active by a previous process can never finish."""
        with self._db.session.begin() as session:
            active = [s.value for s in RunStatus if s.is_active]
            rows = list(session.scalars(select(RunRow).where(RunRow.status.in_(active))))
            for row in rows:
                row.status = RunStatus.FAILED
                row.error = "The backend stopped while this run was in progress."
                row.updated_at = utc_now()
            return len(rows)

    # ---- JSON documents -------------------------------------------------
    def _save(self, run_id: str, kind: str, payload: object) -> None:
        with self._db.session.begin() as session:
            session.merge(DocumentRow(run_id=run_id, kind=kind, payload=payload))

    def _load(self, run_id: str, kind: str):
        with self._db.session() as session:
            row = session.get(DocumentRow, (run_id, kind))
            return row.payload if row else None

    def _load_one(self, run_id: str, kind: str, model: type[M]) -> M | None:
        payload = self._load(run_id, kind)
        return model.model_validate(payload) if payload is not None else None

    def _load_many(self, run_id: str, kind: str, model: type[M]) -> list[M]:
        return [model.model_validate(item) for item in (self._load(run_id, kind) or [])]

    @staticmethod
    def _dump(items: list[M]) -> list[dict]:
        return [item.model_dump(mode="json") for item in items]

    def save_scan(self, run_id: str, scan: ScanResult) -> None:
        self._save(run_id, "scan", scan.model_dump(mode="json"))

    def get_scan(self, run_id: str) -> ScanResult | None:
        return self._load_one(run_id, "scan", ScanResult)

    def save_document(self, run_id: str, document: AppDocument) -> None:
        self._save(run_id, "document", document.model_dump(mode="json"))

    def get_document(self, run_id: str) -> AppDocument | None:
        return self._load_one(run_id, "document", AppDocument)

    def save_test_cases(self, run_id: str, cases: list[TestCase]) -> None:
        self._save(run_id, "test_cases", self._dump(cases))

    def get_test_cases(self, run_id: str) -> list[TestCase]:
        return self._load_many(run_id, "test_cases", TestCase)

    def save_results(self, run_id: str, results: list[TestResult]) -> None:
        self._save(run_id, "results", self._dump(results))

    def get_results(self, run_id: str) -> list[TestResult]:
        return self._load_many(run_id, "results", TestResult)

    def save_findings(self, run_id: str, findings: list[Finding]) -> None:
        self._save(run_id, "findings", self._dump(findings))

    def get_findings(self, run_id: str) -> list[Finding]:
        return self._load_many(run_id, "findings", Finding)

    # ---- events and audit ----------------------------------------------
    def add_event(self, run_id: str, stage: str, message: str, level: str = "info") -> None:
        with self._db.session.begin() as session:
            session.add(EventRow(run_id=run_id, ts=utc_now(), level=level, stage=stage, message=redact(message)))

    def events_after(self, run_id: str, after: int, limit: int = 500) -> list[RunEvent]:
        with self._db.session() as session:
            query = (select(EventRow).where(EventRow.run_id == run_id, EventRow.seq > after)
                     .order_by(EventRow.seq).limit(limit))
            return [RunEvent(seq=r.seq, ts=r.ts, level=r.level, stage=r.stage, message=r.message)
                    for r in session.scalars(query)]

    def save_review(self, run_id: str, findings: list[Finding], events: list[AuditEvent]) -> None:
        """Save changed findings and their audit entries in one transaction."""
        with self._db.session.begin() as session:
            session.merge(DocumentRow(run_id=run_id, kind="findings", payload=self._dump(findings)))
            session.add_all(AuditRow(run_id=run_id, payload=e.model_dump(mode="json")) for e in events)

    def get_audit(self, run_id: str) -> list[AuditEvent]:
        with self._db.session() as session:
            query = select(AuditRow).where(AuditRow.run_id == run_id).order_by(AuditRow.seq)
            return [AuditEvent.model_validate(row.payload) for row in session.scalars(query)]
