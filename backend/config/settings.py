"""Application settings.

Every setting is read here and nowhere else. Values come from, in priority order:
real environment variables, then ``backend/config/.env``, then the defaults below.
The .env path is absolute, so loading does not depend on the working directory.
"""

from __future__ import annotations

import os
import shutil
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_DIR = Path(__file__).resolve().parent
BASE_DIR = CONFIG_DIR.parent
ENV_FILE = CONFIG_DIR / ".env"

# Environment variable that holds the API key for each LiteLLM provider prefix.
PROVIDER_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "ollama": None,  # local server, no key
    "ollama_chat": None,
}


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8000
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_origin_regex: str = ""
    allowed_hosts: str = "localhost,127.0.0.1"
    session_hours: int = Field(8, ge=1, le=168)
    login_max_attempts: int = Field(5, ge=3, le=50)
    login_lock_minutes: int = Field(15, ge=1, le=1440)

    llm_mode: Literal["auto", "live", "simulated"] = "auto"
    llm_model: str = ""
    llm_fallback_models: str = ""
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 2
    llm_max_tokens: int = Field(4000, ge=200, le=32000)
    llm_requests_per_minute: int = Field(0, ge=0, le=1000)  # 0 = no pacing
    llm_send_screenshots: bool = True

    allow_private_targets: bool = False
    trusted_targets: str = "localhost:8000,127.0.0.1:8000"
    max_pages: int = Field(25, ge=1, le=60)
    max_steps: int = Field(40, ge=3, le=60)
    crawl_max_actions: int = Field(150, ge=10, le=600)
    crawl_fill_forms: bool = True
    crawl_allow_transactions: bool = True  # may press Finish / Place order / Pay: use test sites only
    test_allow_destructive: bool = False  # lets personas use delete / cancel / unsubscribe controls
    max_test_cases: int = Field(8, ge=1, le=20)
    max_parallel_personas: int = Field(3, ge=1, le=6)
    keyboard_audit_max_tabs: int = Field(40, ge=5, le=150)

    node_bin: str = ""
    headless: bool = True
    browser_sandbox: bool = False
    viewport_width: int = 1280
    viewport_height: int = 800
    mcp_timeout_seconds: int = 45

    log_level: str = "INFO"
    log_retention_days: int = Field(14, ge=1)
    log_dir: Path = BASE_DIR / "logs"
    storage_dir: Path = BASE_DIR / "storage"

    # ---- derived values -------------------------------------------------
    @property
    def cors_origins(self) -> list[str]:
        return [origin.rstrip("/") for origin in _csv(self.allowed_origins)]

    @property
    def host_allowlist(self) -> list[str]:
        return _csv(self.allowed_hosts)

    @property
    def trusted_target_set(self) -> set[str]:
        return {item.lower() for item in _csv(self.trusted_targets)}

    @property
    def model_chain(self) -> list[str]:
        """Configured models (primary first) that have the credentials they need."""
        chain = ([self.llm_model] if self.llm_model else []) + _csv(self.llm_fallback_models)
        usable = []
        for model in chain:
            key_name = PROVIDER_KEYS.get(model.split("/", 1)[0], "")
            if key_name is None or not key_name or os.environ.get(key_name):
                usable.append(model)
        return usable

    @property
    def effective_llm_mode(self) -> Literal["live", "simulated"]:
        if self.llm_mode == "auto":
            return "live" if self.model_chain else "simulated"
        return self.llm_mode

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.storage_dir / 'uxagent.db'}"

    @property
    def mcp_runtime_dir(self) -> Path:
        return BASE_DIR / "mcp_runtime"

    @property
    def demo_shop_dir(self) -> Path:
        return BASE_DIR / "demo_shop"

    @property
    def personas_file(self) -> Path:
        return CONFIG_DIR / "personas.yaml"

    def resolve_node(self) -> str | None:
        """Find Node.js: explicit setting, the active ux_venv, newest nvm install (>= 20), then PATH."""
        if self.node_bin:
            return self.node_bin
        venv_node = Path(sys.prefix) / "bin" / "node"
        if sys.prefix != sys.base_prefix and venv_node.is_file():
            return str(venv_node)
        versions: list[tuple[tuple[int, ...], Path]] = []
        for path in (Path.home() / ".nvm" / "versions" / "node").glob("v*/bin/node"):
            try:
                number = tuple(int(part) for part in path.parts[-3].lstrip("v").split("."))
            except ValueError:
                continue
            if number[0] >= 20:
                versions.append((number, path))
        if versions:
            return str(max(versions)[1])
        return shutil.which("node")


@lru_cache
def get_settings() -> Settings:
    # LiteLLM reads provider keys from os.environ, so export the .env file too.
    load_dotenv(ENV_FILE, override=False)
    settings = Settings()
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings
