"""Shared base class for agents and the progress reporter."""

from __future__ import annotations

import logging
from abc import ABC

from app.repositories.run_repository import RunRepository


class RunReporter:
    """Writes each step to the rotating log files AND to the run's live event feed."""

    def __init__(self, repository: RunRepository) -> None:
        self._repository = repository

    def emit(self, run_id: str, stage: str, message: str, level: str = "info") -> None:
        logging.getLogger(f"run.{stage}").log(getattr(logging, level.upper(), logging.INFO), "%s", message)
        self._repository.add_event(run_id, stage, message, level)


class BaseAgent(ABC):
    name: str = "agent"

    def __init__(self, reporter: RunReporter) -> None:
        self._reporter = reporter
        self.log = logging.getLogger(f"agent.{self.name}")

    def report(self, run_id: str, message: str, level: str = "info") -> None:
        self._reporter.emit(run_id, self.name, message, level)
