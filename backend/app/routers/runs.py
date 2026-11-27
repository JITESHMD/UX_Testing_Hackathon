"""Run lifecycle and live progress."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.core.security import require_user
from app.routers.deps import get_run_service
from app.schemas.run import CreateRunRequest, ExecuteRequest, RunDetail, RunEvent, RunSummary
from app.services.run_service import RunService

router = APIRouter(prefix="/api/runs", tags=["runs"], dependencies=[Depends(require_user)])


@router.get("", response_model=list[RunSummary])
async def list_runs(service: RunService = Depends(get_run_service)):
    return service.list()


# These handlers are async on purpose: they start asyncio tasks on the server's event loop.
@router.post("", response_model=RunSummary, status_code=201)
async def create_run(body: CreateRunRequest, service: RunService = Depends(get_run_service)):
    return service.create(body)


@router.get("/{run_id}", response_model=RunDetail)
async def get_run(run_id: str, service: RunService = Depends(get_run_service)):
    return service.detail(run_id)


@router.delete("/{run_id}")
async def delete_run(run_id: str, service: RunService = Depends(get_run_service)) -> dict:
    service.delete(run_id)
    return {"deleted": run_id}


@router.post("/{run_id}/execute", response_model=RunSummary)
async def execute_run(run_id: str, body: ExecuteRequest, service: RunService = Depends(get_run_service)):
    return service.execute(run_id, body)


@router.post("/{run_id}/resume", response_model=RunSummary)
async def resume_run(run_id: str, service: RunService = Depends(get_run_service)):
    return service.resume(run_id)


@router.post("/{run_id}/cancel", response_model=RunSummary)
async def cancel_run(run_id: str, service: RunService = Depends(get_run_service)):
    return service.cancel(run_id)


@router.get("/{run_id}/events", response_model=list[RunEvent])
async def list_events(run_id: str, after: int = Query(0, ge=0), service: RunService = Depends(get_run_service)):
    service.summary(run_id)
    return service.events(run_id, after)


@router.get("/{run_id}/stream")
async def stream_events(run_id: str, request: Request, after: int = Query(0, ge=0),
                        service: RunService = Depends(get_run_service)):
    """Server-Sent Events. The stream ends when the run stops being active."""
    service.summary(run_id)  # 404 before the stream starts

    async def feed():
        last, idle = after, 0
        while not await request.is_disconnected():
            status = service.summary(run_id).status  # read BEFORE events so none are missed
            events = service.events(run_id, last)
            for item in events:
                last = item.seq
                yield f"event: log\ndata: {item.model_dump_json()}\n\n"
            if events:
                idle = 0
                yield f"event: status\ndata: {status.value}\n\n"
            elif not status.is_active:
                yield f"event: end\ndata: {status.value}\n\n"
                return
            else:
                idle += 1
                if idle % 20 == 0:
                    yield ": keep-alive\n\n"
            await asyncio.sleep(0.7)

    return StreamingResponse(feed(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
