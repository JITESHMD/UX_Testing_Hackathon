from fastapi import APIRouter, Depends, Query

from app.container import Container
from app.core.security import require_user
from app.routers.deps import get_container
from app.schemas.stats import DashboardStats

router = APIRouter(prefix="/api/stats", tags=["dashboard"], dependencies=[Depends(require_user)])


@router.get("", response_model=DashboardStats)
def dashboard(site: str = Query("", max_length=300), container: Container = Depends(get_container)):
    return container.stats.dashboard(container.run_service.personas, site)
