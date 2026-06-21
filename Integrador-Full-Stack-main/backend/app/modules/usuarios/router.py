from typing import Annotated
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlmodel import Session

from app.core.config import settings
from app.core.database import get_session
from app.core.deps import get_current_active_user, require_role
from app.core.rate_limit import check_auth_rate_limit, clear_failed_attempts, record_failed_attempt
from app.modules.usuarios.models import (
    UsuarioCreate, UsuarioPublic, LoginRequest,
    RolPublic, AsignarRolRequest,
)
from app.modules.usuarios.service import UsuarioService

router = APIRouter()


def get_service(session: Annotated[Session, Depends(get_session)]) -> UsuarioService:
    return UsuarioService(session)


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/auth",
    )
    # Cookie no-httpOnly exclusiva para WebSocket — el JS la lee y la pasa como ?token=
    # No es un riesgo mayor: el JWT está firmado y solo sirve para leer eventos push.
    response.set_cookie(
        key="ws_token",
        value=access_token,
        httponly=False,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/registro", response_model=UsuarioPublic, status_code=status.HTTP_201_CREATED)
def register(
    data: UsuarioCreate,
    response: Response,
    request: Request,
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    check_auth_rate_limit(request)
    try:
        result = svc.register(data)
    except HTTPException:
        record_failed_attempt(request)
        raise
    clear_failed_attempts(request)
    _set_auth_cookies(response, result.access_token, result.refresh_token)
    return result.user


@router.post("/login", response_model=UsuarioPublic)
def login(
    data: LoginRequest,
    response: Response,
    request: Request,
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    check_auth_rate_limit(request)
    try:
        result = svc.authenticate(data.email, data.password)
    except HTTPException:
        record_failed_attempt(request)
        raise
    clear_failed_attempts(request)
    _set_auth_cookies(response, result.access_token, result.refresh_token)
    return result.user


@router.post("/refresh", status_code=status.HTTP_200_OK)
def refresh(
    response: Response,
    svc: Annotated[UsuarioService, Depends(get_service)],
    refresh_token: Annotated[str | None, Cookie()] = None,
):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No hay refresh token",
        )
    result = svc.refresh(refresh_token)
    _set_auth_cookies(response, result.access_token, result.refresh_token)
    return {"ok": True}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    svc: Annotated[UsuarioService, Depends(get_service)],
    refresh_token: Annotated[str | None, Cookie()] = None,
):
    svc.logout(refresh_token)
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/auth")
    response.delete_cookie("ws_token", path="/")


@router.get("/me", response_model=UsuarioPublic)
def read_me(
    current_user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
):
    return current_user


@router.get("/roles", response_model=list[RolPublic])
def list_roles(
    _user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.list_roles()


@router.post("/admin/usuarios/{usuario_id}/roles", response_model=UsuarioPublic)
def asignar_rol(
    usuario_id: int,
    data: AsignarRolRequest,
    admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.asignar_rol(usuario_id, data, asignado_por_id=admin.id)


@router.delete("/admin/usuarios/{usuario_id}/roles/{rol_codigo}", response_model=UsuarioPublic)
def quitar_rol(
    usuario_id: int,
    rol_codigo: str,
    _admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.quitar_rol(usuario_id, rol_codigo)


@router.get("/admin/usuarios", response_model=list[UsuarioPublic])
def list_users(
    _admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.list_all()


@router.post("/admin/usuarios/{user_id}/desactivar", response_model=UsuarioPublic)
def deactivate_user(
    user_id: int,
    _admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.soft_delete(user_id)


@router.post("/admin/usuarios/{user_id}/activar", response_model=UsuarioPublic)
def activate_user(
    user_id: int,
    _admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    svc: Annotated[UsuarioService, Depends(get_service)],
):
    return svc.restore(user_id)
