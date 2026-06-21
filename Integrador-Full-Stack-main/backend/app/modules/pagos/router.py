import json
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlmodel import Session

from app.core.config import settings
from app.core.database import get_session, SessionLocal
from app.core.deps import get_current_active_user
from app.core.ws_manager import ws_manager
from app.modules.usuarios.models import UsuarioPublic
from app.modules.pagos.schemas import (
    CrearPagoRequest, CrearPagoResponse, PagoPublic,
    CrearPreferenciaRequest, ConfirmarPagoRequest, ConfirmarPagoResponse,
)
from app.modules.pagos.service import PagoService, firma_valida

router = APIRouter()


def get_service(session: Annotated[Session, Depends(get_session)]) -> PagoService:
    return PagoService(session)


def _procesar_en_background(payment_id: str) -> None:
    """Procesa la notificación del webhook con su propia sesión de BD."""
    try:
        with SessionLocal() as session:
            PagoService(session).procesar_pago(payment_id)
    except Exception as e:  # nunca dejamos que reviente el background task
        print(f"[MP Webhook] Error procesando pago {payment_id}: {e}")


@router.post("/preferencia", response_model=CrearPagoResponse, status_code=status.HTTP_201_CREATED)
def crear_preferencia_carrito(
    svc: Annotated[PagoService, Depends(get_service)],
    user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
    data: CrearPreferenciaRequest | None = None,
):
    """Crea una preferencia MP para el carrito activo del usuario. El pedido queda
    PENDIENTE hasta que el pago se apruebe (vía webhook o /pagos/confirmar).
    Acepta opcionalmente la direccion_id de entrega elegida en el checkout."""
    return svc.crear_preferencia_desde_carrito(
        usuario_id=user.id,
        direccion_id=data.direccion_id if data else None,
    )


@router.post("/crear", response_model=CrearPagoResponse, status_code=status.HTTP_201_CREATED)
def crear_pago(
    data: CrearPagoRequest,
    svc: Annotated[PagoService, Depends(get_service)],
    user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
):
    """Crea una preferencia de pago en MercadoPago dado un pedido_id explícito."""
    return svc.crear_preferencia(data.pedido_id, usuario_id=user.id, roles=user.roles)


@router.post("/confirmar", response_model=ConfirmarPagoResponse)
async def confirmar_pago(
    data: ConfirmarPagoRequest,
    svc: Annotated[PagoService, Depends(get_service)],
    _user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
):
    """Verifica un pago contra MP y, si está aprobado, confirma el pedido. La llama
    la success page con el payment_id que adjunta MP al volver del checkout. La
    confirmación es autoritativa en el backend (no se confía en el front)."""
    if not data.payment_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Falta el identificador de pago.")
    resultado = svc.procesar_pago(data.payment_id)
    if resultado["confirmado"]:
        await ws_manager.broadcast_pedido(resultado["pedido_id"], {
            "evento": "pedido_actualizado",
            "pedido_id": resultado["pedido_id"],
            "estado_codigo": resultado["estado_codigo"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    return resultado


@router.post("/verificar", response_model=ConfirmarPagoResponse)
async def verificar_pago(
    data: CrearPagoRequest,
    svc: Annotated[PagoService, Depends(get_service)],
    user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
):
    """Reconcilia el pago de un pedido contra MP (busca por external_reference) y
    confirma si está aprobado. Lo usa la success page como fallback cuando no hay
    payment_id en la URL, o para recuperar un pago que quedó sin confirmar."""
    resultado = svc.verificar_pago_pedido(data.pedido_id, usuario_id=user.id, roles=user.roles)
    if resultado["confirmado"]:
        await ws_manager.broadcast_pedido(resultado["pedido_id"], {
            "evento": "pedido_actualizado",
            "pedido_id": resultado["pedido_id"],
            "estado_codigo": resultado["estado_codigo"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    return resultado


@router.get("/retorno")
def retorno_mp(request: Request):
    """Puente de retorno de MercadoPago. MP redirige acá (al navegador) con el
    resultado del pago. Confirmamos el pago del lado servidor y reenviamos al
    frontend, pasándole el payment_id para que muestre el resultado y limpie el
    carrito. Evita el problema de 'mixed content' del frontend en localhost."""
    qp = dict(request.query_params)
    pedido = qp.get("pedido", "")
    payment_id = qp.get("payment_id") or qp.get("collection_id") or ""

    if payment_id:
        try:
            with SessionLocal() as session:
                PagoService(session).procesar_pago(payment_id)
        except Exception as e:  # best-effort: igual redirigimos al frontend
            print(f"[MP retorno] Error confirmando pago {payment_id}: {e}")

    frontend = settings.FRONTEND_URL.rstrip("/")
    url = f"{frontend}/pago/success?pedido={pedido}"
    if payment_id:
        url += f"&payment_id={payment_id}"
    return RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def webhook_mp(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """IPN webhook de MercadoPago. No requiere autenticación — MP lo llama directo.
    Valida la firma, responde 200 inmediato y procesa el pago en background."""
    raw = await request.body()
    try:
        body = json.loads(raw) if raw else {}
    except Exception:
        body = {}
    query_params = dict(request.query_params)
    headers = {k.lower(): v for k, v in request.headers.items()}

    if not firma_valida(headers, query_params, body):
        # Respondemos 200 igual (para que MP no reintente) pero no procesamos
        return {"status": "invalid_signature"}

    notification_type = body.get("type") or query_params.get("topic")
    payment_id = (
        (body.get("data", {}) or {}).get("id")
        or query_params.get("data.id")
        or query_params.get("id")
    )
    if notification_type == "payment" and payment_id:
        background_tasks.add_task(_procesar_en_background, str(payment_id))

    return {"status": "ok"}


@router.get("/{pedido_id}", response_model=list[PagoPublic])
def get_pagos(
    pedido_id: int,
    svc: Annotated[PagoService, Depends(get_service)],
    user: Annotated[UsuarioPublic, Depends(get_current_active_user)],
):
    """Devuelve todos los intentos de pago de un pedido."""
    return svc.get_pagos(pedido_id, usuario_id=user.id, roles=user.roles)
