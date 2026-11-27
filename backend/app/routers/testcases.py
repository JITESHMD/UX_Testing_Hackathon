from fastapi import APIRouter, Depends

from app.core.security import require_user
from app.routers.deps import get_run_service
from app.schemas.run import UpdateTestCasesRequest
from app.schemas.testcase import TestCase
from app.services.run_service import RunService

router = APIRouter(prefix="/api/runs/{run_id}/testcases", tags=["test cases"],
                   dependencies=[Depends(require_user)])


@router.put("", response_model=list[TestCase])
async def update_test_cases(run_id: str, body: UpdateTestCasesRequest,
                            service: RunService = Depends(get_run_service)):
    return service.update_test_cases(run_id, body.test_cases)
