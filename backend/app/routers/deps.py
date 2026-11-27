from fastapi import Request

from app.container import Container
from app.services.run_service import RunService


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_run_service(request: Request) -> RunService:
    return request.app.state.container.run_service
