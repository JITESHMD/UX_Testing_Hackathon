from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse, Response

from app.container import Container
from app.core.exceptions import InvalidStateError
from app.core.security import require_user
from app.routers.deps import get_container, get_run_service
from app.services import report
from app.services.pdf_report import FunctionalityPdf
from app.services.run_service import RunService

router = APIRouter(prefix="/api/runs/{run_id}/report", tags=["reports"],
                   dependencies=[Depends(require_user)])


def _download(content: str, filename: str, media_type: str) -> PlainTextResponse:
    return PlainTextResponse(content, media_type=media_type,
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# Plain (non-async) handler: building the PDF takes a moment and runs in a worker thread.
@router.get("/functionality.pdf")
def functionality_pdf(run_id: str, container: Container = Depends(get_container)):
    run = container.run_service.detail(run_id)
    if run.document is None:
        raise InvalidStateError("The functionality document is not ready yet.")
    content = FunctionalityPdf().render(
        run.document, run.engine, lambda relative: container.store.resolve(run_id, relative).read_bytes())
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="functionality-{run_id}.pdf"'})


@router.get("/markdown")
async def markdown_report(run_id: str, service: RunService = Depends(get_run_service)):
    return _download(report.markdown(service.detail(run_id)), f"ux-report-{run_id}.md", "text/markdown")


@router.get("/jira.csv")
async def jira_report(run_id: str, service: RunService = Depends(get_run_service)):
    return _download(report.jira_csv(service.detail(run_id)), f"jira-{run_id}.csv", "text/csv")
