"""Screenshot storage on local disk: storage/runs/<run_id>/<relative path>."""

from __future__ import annotations

import io
import shutil
from pathlib import Path

from PIL import Image

from app.core.exceptions import NotFoundError

MAX_WIDTH = 1024


class ArtifactStore:
    def __init__(self, storage_dir: Path) -> None:
        self.root = storage_dir / "runs"
        self.root.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        path = self.root / run_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_screenshot(self, run_id: str, relative: str, image_bytes: bytes) -> str:
        """Downscale to at most 1024px wide, store as WebP, return the relative path."""
        relative = str(Path(relative).with_suffix(".webp"))
        target = self.run_dir(run_id) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.width > MAX_WIDTH:
                image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)))
            image.convert("RGB").save(target, "WEBP", quality=72)
        return relative

    def delete_run(self, run_id: str) -> None:
        """Delete one run's screenshot folder. Only a direct child of the runs folder is ever removed."""
        target = (self.root / run_id).resolve()
        if target.parent != self.root.resolve():
            raise NotFoundError("Run folder not found.")
        if target.is_dir():
            shutil.rmtree(target)

    def resolve(self, run_id: str, relative: str) -> Path:
        """Return a file inside the run folder; reject anything that escapes it."""
        base = (self.root / run_id).resolve()
        target = (base / relative).resolve()
        if not base.is_relative_to(self.root.resolve()) or base == self.root.resolve():
            raise NotFoundError("Artifact not found.")
        if not target.is_relative_to(base) or not target.is_file() or target.suffix != ".webp":
            raise NotFoundError("Artifact not found.")
        return target
