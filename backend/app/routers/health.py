from fastapi import APIRouter, Depends

from app.container import Container
from app.core.security import require_user
from app.routers.deps import get_container
from app.schemas.persona import Persona

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(container: Container = Depends(get_container)) -> dict:
    """Public: reveals only what the sign-in page needs."""
    return {"status": "ok" if not container.browser_factory.check() else "degraded",
            "setup_required": container.auth.setup_required}


@router.get("/system", dependencies=[Depends(require_user)])
def system(container: Container = Depends(get_container)) -> dict:
    settings = container.settings
    live = settings.effective_llm_mode == "live"
    return {"engine": settings.effective_llm_mode,
            "model": settings.model_chain[0] if live and settings.model_chain else None,
            "browser_problem": container.browser_factory.check(),
            "limits": {"max_pages": settings.max_pages, "max_test_cases": settings.max_test_cases}}


@router.get("/personas", response_model=list[Persona], dependencies=[Depends(require_user)])
def personas(container: Container = Depends(get_container)):
    return list(container.run_service.personas.values())
