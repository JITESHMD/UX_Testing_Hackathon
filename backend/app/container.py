"""Builds every object once and wires dependencies together."""

from __future__ import annotations

import yaml

from app.agents.analyst import AnalystAgent
from app.agents.base import RunReporter
from app.agents.documenter import DocumenterAgent
from app.agents.executor import ExecutorAgent
from app.agents.orchestrator import Orchestrator
from app.agents.scanner import ScannerAgent
from app.agents.test_generator import TestGeneratorAgent
from app.repositories.database import Database
from app.repositories.run_repository import RunRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.stats import StatsService
from app.services.vault import SecretVault
from app.schemas.persona import Persona
from app.services.accessibility import AccessibilityAuditor
from app.services.llm import LLMClient
from app.services.mcp_client import MCPSessionFactory
from app.services.run_service import RunService
from app.services.storage import ArtifactStore
from app.services.url_guard import UrlGuard
from config.settings import Settings


def load_personas(settings: Settings) -> dict[str, Persona]:
    raw = yaml.safe_load(settings.personas_file.read_text(encoding="utf-8"))
    personas = [Persona.model_validate(item) for item in raw]
    return {p.id: p for p in personas}


class Container:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        database = Database(settings.database_url)
        self.repository = RunRepository(database)
        self.auth = AuthService(UserRepository(database), settings)
        self.stats = StatsService(self.repository)
        vault = SecretVault(settings.storage_dir)
        self.store = ArtifactStore(settings.storage_dir)
        self.browser_factory = MCPSessionFactory(settings)
        self.llm = LLMClient(settings)
        personas = load_personas(settings)
        reporter = RunReporter(self.repository)
        guard = UrlGuard(settings)
        auditor = AccessibilityAuditor()
        orchestrator = Orchestrator(
            settings, self.repository, reporter,
            ScannerAgent(reporter, settings, self.browser_factory, guard, auditor, self.store),
            DocumenterAgent(reporter, self.llm),
            TestGeneratorAgent(reporter, self.llm, guard),
            ExecutorAgent(reporter, settings, self.browser_factory, guard, auditor, self.store, self.llm),
            AnalystAgent(reporter, self.llm),
            personas,
            vault,
        )
        self.run_service = RunService(settings, self.repository, reporter, orchestrator, guard, self.llm, personas,
                                      vault, self.store)
