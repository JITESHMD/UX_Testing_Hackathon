import logging

import pytest

from app.core.exceptions import NotFoundError, UnsafeTargetError
from app.core.logging import redact, setup_logging
from app.services.report import _cell
from app.services.storage import ArtifactStore
from app.services.url_guard import UrlGuard


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "http://127.0.0.1:5432/", "http://10.0.0.5/", "http://169.254.169.254/latest/meta-data",
    "http://[::1]:6379/", "http://user:pw@example.com/",
])
def test_unsafe_targets_are_rejected(settings, url):
    with pytest.raises(UnsafeTargetError):
        UrlGuard(settings).validate_target(url)


def test_bundled_demo_shop_is_trusted(settings):
    assert UrlGuard(settings).validate_target("http://localhost:8000/demo-shop/v1/")


@pytest.mark.parametrize("path", ["../other/shot.webp", "../../uxagent.db", "/etc/passwd"])
def test_artifacts_cannot_escape_the_run_folder(settings, path):
    store = ArtifactStore(settings.storage_dir)
    store.run_dir("run1")
    with pytest.raises(NotFoundError):
        store.resolve("run1", path)


def test_secrets_are_redacted():
    text = redact('api_key=abc123 {"password": "hunter2"} sk-abcdefgh12345678')
    assert "abc123" not in text and "hunter2" not in text and "sk-abcdefgh" not in text


def test_logs_rotate_daily_with_retention(settings):
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        setup_logging(settings)
        rotating = [h for h in root.handlers if hasattr(h, "backupCount")]
        assert len(rotating) == 2
        assert all(h.when == "MIDNIGHT" and h.backupCount == 14 for h in rotating)
        logging.getLogger("t").error("boom")
        assert "boom" in (settings.log_dir / "error.log").read_text()
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        for handler in before:
            root.addHandler(handler)


def test_csv_formula_injection_is_neutralised():
    assert _cell("=HYPERLINK(1)").startswith("'")
