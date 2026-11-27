from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.container import Container
from app.core.security import require_viewer
from app.routers.deps import get_container

router = APIRouter(prefix="/api/artifacts", tags=["artifacts"], dependencies=[Depends(require_viewer)])


@router.get("/{run_id}/{relative:path}")
def get_artifact(run_id: str, relative: str, container: Container = Depends(get_container)):
    return FileResponse(container.store.resolve(run_id, relative), media_type="image/webp",
                        headers={"Cache-Control": "private, max-age=86400"})
