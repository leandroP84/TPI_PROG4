import hashlib
import hmac
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import mercadopago
from fastapi import HTTPException, status
from sqlmodel import Session

from app.core.config import settings
from app.modules.pagos.schemas import CrearPagoResponse, PagoPublic
from app.modules.pedidos.models import Pago
from app.modules.pedidos.unit_of_work import PedidoUnitOfWork


def _get_sdk() -> mercadopago.SDK:
    if not settings.MERCADOPAGO_ACCESS_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MercadoPago no está configurado. Revisá MERCADOPAGO_ACCESS_TOKEN en el .env.",
        )
    return mercadopago.SDK(settings.MERCADOPAGO_ACCESS_TOKEN)


def _es_localhost(url: str) -> bool:
    return "localhost" in url or "127.0.0.1" in url


def firma_valida(headers: dict, query_params: dict, body: dict) -> bool:
    """Valida la firma x-signature del webhook de MP (HMAC-SHA256).
    Si no hay MP_WEBHOOK_SECRET configurado, se omite la validación (modo dev)."""
    secret = settings.MP_WEBHOOK_SECRET
    if not secret:
        return True

    signature = headers.get("x-signature")
    if not signature:
        return False
    partes = dict(p.split("=", 1) for p in signature.split(",") if "=" in p)
    ts = partes.get("ts")
    v1 = partes.get("v1")
    data_id = (
        query_params.get("data.id")
        or (body.get("data", {}) or {}).get("id")
        or query_params.get("id")
    )
    if not (ts and v1 and data_id):
        return False

    request_id = headers.get("x-request-id", "")
    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    computed = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, v1)


class PagoService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def crear_preferencia_desde_carrito(
        self, usuario_id: int, direccion_id: int | None = None
    ) -> "CrearPagoResponse":
        """Toma el carrito activo (PENDIENTE sin pago), valida disponibilidad de
        stock SIN descontar, asocia la dirección de entrega elegida (recalculando
        el costo de envío), lo marca con forma de pago MERCADOPAGO y crea la
        preferencia. El pedido queda PENDIENTE: solo se confirma y se descuenta el
        stock cuando el pago es aprobado (vía webhook o /pagos/confirmar)."""
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_carrito_activo(usuario_id)
            if not pedido:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No hay carrito activo. Agregá productos antes de pagar.",
                )
            items = uow.detalles.get_by_pedido(pedido.id)
            if not items:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El carrito está vacío.",
                )

            # Validar disponibilidad SIN descontar (el descuento ocurre al aprobarse el pago)
            for item in items:
                producto = uow.productos.get_by_id(item.producto_id)
                if not producto or producto.deleted_at is not None:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Producto id={item.producto_id} ya no está disponible")
                if not producto.disponible:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Producto '{producto.nombre}' no está disponible")
                if producto.tipo_producto == "terminado" and producto.stock_cantidad < item.cantidad:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Stock insuficiente para '{producto.nombre}'")

            # Asociar la dirección de entrega y recalcular el costo de envío.
            if direccion_id is not None:
                from app.modules.direcciones.models import DireccionEntrega
                direccion = self._session.get(DireccionEntrega, direccion_id)
                if not direccion or direccion.deleted_at is not None or direccion.usuario_id != usuario_id:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail="Dirección de entrega inválida.")
                pedido.direccion_id = direccion_id
                pedido.costo_envio = Decimal("50.00")
            else:
                pedido.direccion_id = None
                pedido.costo_envio = Decimal("0.00")
            pedido.total = pedido.subtotal + pedido.costo_envio

            pedido.forma_pago_codigo = "MERCADOPAGO"
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)
            pedido_id = pedido.id

        return self.crear_preferencia(pedido_id, usuario_id=usuario_id, roles=["CLIENT"])

    def crear_preferencia(
        self, pedido_id: int, usuario_id: int, roles: list[str], payer_email: str | None = None
    ) -> CrearPagoResponse:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_by_id(pedido_id)
            if not pedido or pedido.deleted_at is not None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="Pedido no encontrado")

            if "CLIENT" in roles and "ADMIN" not in roles and "PEDIDOS" not in roles:
                if pedido.usuario_id != usuario_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                        detail="Permisos insuficientes")

            if pedido.forma_pago_codigo != "MERCADOPAGO":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Este pedido no usa MercadoPago como forma de pago.",
                )

            if pedido.estado_codigo not in ("pendiente", "confirmado"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"No se puede iniciar un pago para un pedido en estado '{pedido.estado_codigo}'.",
                )

            # Solo bloqueamos si el pedido YA tiene un pago aprobado (evita doble cobro).
            # Un pago pendiente o rechazado de un intento anterior NO bloquea: el
            # usuario puede reintentar el pago del mismo carrito.
            pagos_previos = uow.pagos.get_by_pedido(pedido_id)
            if any(p.mp_status == "approved" for p in pagos_previos):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Este pedido ya tiene un pago aprobado.",
                )

            idempotency_key = str(uuid4())
            # external_reference = "<pedido_id>_<uuid>": prefijo con el id del pedido
            # (procesar_pago lo recupera con split("_")[0]) + sufijo único por intento
            # para permitir reintentar el pago si uno falla (el campo es UNIQUE).
            external_reference = f"{pedido_id}_{uuid4().hex[:8]}"

            sdk = _get_sdk()
            backend = settings.BACKEND_URL.rstrip("/")
            backend_local = _es_localhost(backend)
            # back_urls al BACKEND (/pagos/retorno): MP redirige el navegador ahí,
            # el backend confirma el pago server-side y reenvía al frontend. Con el
            # backend en https (ngrok) auto_return hace que MP redirija SOLO, sin
            # botón. Un solo túnel y sin mixed-content (el frontend sigue en localhost).
            retorno = f"{backend}/api/v1/pagos/retorno"
            preference_data = {
                "items": [{
                    "title": f"Pedido #{pedido_id} — Food Store",
                    "quantity": 1,
                    "unit_price": float(pedido.total),
                    "currency_id": "ARS",
                }],
                "external_reference": external_reference,
                **({"payer": {"email": payer_email}} if payer_email else {}),
                "back_urls": {
                    "success": f"{retorno}?pedido={pedido_id}&resultado=success",
                    "failure": f"{retorno}?pedido={pedido_id}&resultado=failure",
                    "pending": f"{retorno}?pedido={pedido_id}&resultado=pending",
                },
                **({"notification_url": f"{backend}/api/v1/pagos/webhook"} if not backend_local else {}),
                **({"auto_return": "approved"} if backend.startswith("https://") else {}),
            }

            result = sdk.preference().create(preference_data)
            if result["status"] >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Error al crear la preferencia en MercadoPago: {result.get('response')}",
                )

            preference = result["response"]

            uow.pagos.add(Pago(
                pedido_id=pedido_id,
                mp_status="pending",
                external_reference=external_reference,
                idempotency_key=idempotency_key,
                transaction_amount=Decimal(str(pedido.total)),
            ))

        return CrearPagoResponse(
            preference_id=preference["id"],
            init_point=preference["init_point"],
            sandbox_init_point=preference.get("sandbox_init_point"),
        )

    def get_pagos(
        self, pedido_id: int, usuario_id: int, roles: list[str]
    ) -> list[PagoPublic]:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_by_id(pedido_id)
            if not pedido or pedido.deleted_at is not None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="Pedido no encontrado")
            if "CLIENT" in roles and "ADMIN" not in roles and "PEDIDOS" not in roles:
                if pedido.usuario_id != usuario_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                        detail="Permisos insuficientes")
            pagos = uow.pagos.get_by_pedido(pedido_id)
        return [PagoPublic.model_validate(p) for p in pagos]

    def procesar_pago(self, payment_id: str) -> dict:
        """Consulta el pago en MP, hace upsert idempotente del registro Pago y, si
        está 'approved', confirma el pedido (descuenta stock). Es la lógica
        compartida por el webhook y por /pagos/confirmar (success page).
        Devuelve un resumen { pedido_id, estado_codigo, mp_status, confirmado }."""
        sdk = _get_sdk()
        result = sdk.payment().get(str(payment_id))
        if result["status"] >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="No se pudo verificar el pago en Mercado Pago.",
            )

        payment = result["response"]
        external_reference: str | None = payment.get("external_reference")
        mp_status = payment.get("status") or "unknown"
        if not external_reference:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                detail="El pago no tiene external_reference (pedido).")

        # Upsert del registro de Pago
        with PedidoUnitOfWork(self._session) as uow:
            pago = uow.pagos.get_by_external_reference(external_reference)
            if not pago:
                try:
                    pedido_id = int(external_reference.split("_")[0])
                except (ValueError, IndexError):
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail="external_reference inválido")
                pago = Pago(
                    pedido_id=pedido_id,
                    external_reference=external_reference,
                    idempotency_key=str(uuid4()),
                    transaction_amount=Decimal(str(payment.get("transaction_amount") or 0)),
                    mp_status=mp_status,
                )
            if payment.get("id"):
                pago.mp_payment_id = int(payment["id"])
            pago.mp_status = mp_status
            pago.mp_status_detail = payment.get("status_detail")
            pago.payment_method_id = payment.get("payment_method_id")
            pago.updated_at = datetime.now(timezone.utc)
            uow.pagos.add(pago)
            pedido_id = pago.pedido_id

        # Confirmación autoritativa: solo si el pago está aprobado (idempotente)
        confirmado = False
        if mp_status == "approved":
            from app.modules.pedidos.service import PedidoService
            pedido = PedidoService(self._session).confirmar_pago_aprobado(pedido_id)
            confirmado = pedido is not None and pedido.estado_codigo == "confirmado"

        with PedidoUnitOfWork(self._session) as uow:
            ped = uow.pedidos.get_by_id(pedido_id)
            estado_codigo = ped.estado_codigo if ped else None

        return {
            "pedido_id": pedido_id,
            "estado_codigo": estado_codigo,
            "mp_status": mp_status,
            "confirmado": confirmado,
        }

    def verificar_pago_pedido(self, pedido_id: int, usuario_id: int, roles: list[str]) -> dict:
        """Busca en MercadoPago los pagos del pedido (por external_reference) y, si
        hay uno aprobado, confirma el pedido. Sirve cuando no tenemos el payment_id
        (la success page solo recibe el id del pedido) o para reconciliar un pago
        que quedó sin confirmar (p.ej. el navegador no volvió a la app)."""
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_by_id(pedido_id)
            if not pedido or pedido.deleted_at is not None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="Pedido no encontrado")
            if "CLIENT" in roles and "ADMIN" not in roles and "PEDIDOS" not in roles:
                if pedido.usuario_id != usuario_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                        detail="Permisos insuficientes")
            pagos = uow.pagos.get_by_pedido(pedido_id)
            refs = [p.external_reference for p in pagos]

        sdk = _get_sdk()
        aprobado_id = None
        last_status = "unknown"
        for ref in refs:
            res = sdk.payment().search(filters={"external_reference": ref})
            if res.get("status", 200) >= 400:
                continue
            for pago_mp in (res.get("response", {}) or {}).get("results", []):
                last_status = pago_mp.get("status", last_status)
                if pago_mp.get("status") == "approved":
                    aprobado_id = pago_mp.get("id")
                    break
            if aprobado_id:
                break

        if aprobado_id:
            return self.procesar_pago(str(aprobado_id))

        with PedidoUnitOfWork(self._session) as uow:
            ped = uow.pedidos.get_by_id(pedido_id)
            estado = ped.estado_codigo if ped else None
        return {
            "pedido_id": pedido_id,
            "estado_codigo": estado,
            "mp_status": last_status,
            "confirmado": estado == "confirmado",
        }
