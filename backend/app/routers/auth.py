from fastapi import APIRouter, Depends, Request

from app.container import Container
from app.core.security import bearer_token, require_user
from app.routers.deps import get_container
from app.schemas.auth import LoginRequest, LoginResponse, UserInfo

router = APIRouter(prefix="/api/auth", tags=["sign-in"])


# A plain (non-async) handler: password hashing then runs in a worker thread.
@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, container: Container = Depends(get_container)):
    client = request.client.host if request.client else "unknown"
    return container.auth.login(body.username, body.password.get_secret_value(), client)


@router.post("/logout", dependencies=[Depends(require_user)])
def logout(token: str = Depends(bearer_token), container: Container = Depends(get_container)) -> dict:
    container.auth.logout(token)
    return {"ok": True}


@router.get("/me", response_model=UserInfo)
def me(user: UserInfo = Depends(require_user)):
    return user
