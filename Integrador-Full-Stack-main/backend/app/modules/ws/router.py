from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlmodel import Session, select

from app.core.database import engine
from app.core.security import decode_access_token
from app.core.ws_manager import ws_manager
from app.modules.usuarios.models import Usuario, UsuarioRol

router = APIRouter()


async def _autenticar_ws(token: str) -> dict | None:
    payload = decode_access_token(token)
    if not payload:
        return None
    email: str | None = payload.get("sub")
    if not email:
        return None
    with Session(engine) as session:
        user = session.exec(select(Usuario).where(Usuario.email == email)).first()
        if not user or user.deleted_at is not None:
            return None
        roles = [
            r.rol_codigo
            for r in session.exec(
                select(UsuarioRol).where(UsuarioRol.usuario_id == user.id)
            ).all()
        ]
    return {"usuario_id": user.id, "email": email, "roles": roles}


@router.websocket("/pedidos")
async def ws_pedidos_admin(
    websocket: WebSocket,
    token: str = Query(..., description="Access token JWT"),
):
    ctx = await _autenticar_ws(token)
    if not ctx:
        await websocket.close(code=4401)
        return
    if not any(r in ("ADMIN", "PEDIDOS") for r in ctx["roles"]):
        await websocket.close(code=4403)
        return

    await ws_manager.connect_admin(websocket)
    try:
        while True:
            # Solo necesitamos mantener la conexión abierta — el servidor pushea eventos
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_admin(websocket)


@router.websocket("/pedidos/{pedido_id}")
async def ws_pedido_detalle(
    websocket: WebSocket,
    pedido_id: int,
    token: str = Query(..., description="Access token JWT"),
):
    ctx = await _autenticar_ws(token)
    if not ctx:
        await websocket.close(code=4401)
        return

    await ws_manager.connect_pedido(websocket, pedido_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_pedido(websocket, pedido_id)
