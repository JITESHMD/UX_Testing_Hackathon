import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import Settings  # noqa: E402


@pytest.fixture
def settings(tmp_path):
    (tmp_path / "logs").mkdir()
    return Settings(_env_file=None, log_dir=tmp_path / "logs", storage_dir=tmp_path / "storage",
                    llm_mode="simulated", allowed_hosts="testserver,localhost",
                    allowed_origins="http://localhost:5173")
