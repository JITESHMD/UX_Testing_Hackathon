from fastapi import APIRouter, Depends

from app.core.security import require_user
from app.routers.deps import get_run_service
from app.schemas.finding import Finding, ReviewRequest
from app.services.run_service import RunService

router = APIRouter(prefix="/api/runs/{run_id}/findings", tags=["findings"],
                   dependencies=[Depends(require_user)])


@router.post("/{finding_id}/review", response_model=Finding)
async def review_finding(run_id: str, finding_id: str, body: ReviewRequest,
                         service: RunService = Depends(get_run_service)):
    return service.review(run_id, finding_id, body)
