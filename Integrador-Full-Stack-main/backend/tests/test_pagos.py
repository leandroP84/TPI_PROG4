
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session
from decimal import Decimal

from app.modules.productos.models import Producto
from app.modules.pedidos.models import Pedido


def _insertar_producto(session: Session) -> int:
    p = Producto(
        nombre="Producto Pago Test",
        descripcion="Para tests de pagos",
        precio_base=Decimal("2000.00"),
        precio_sugerido=Decimal("0.00"),
        tipo_producto="terminado",
        stock_cantidad=50,
        disponible=True,
        tiene_alergenos=False,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return p.id


def _insertar_pedido_confirmado(session: Session, usuario_id: int) -> int:
    pedido = Pedido(
        usuario_id=usuario_id,
        estado_codigo="confirmado",
        forma_pago_codigo="MERCADOPAGO",
        subtotal=Decimal("2000.00"),
        costo_envio=Decimal("0.00"),
        total=Decimal("2000.00"),
    )
    session.add(pedido)
    session.commit()
    session.refresh(pedido)
    return pedido.id


def test_get_pagos_sin_autenticacion(client: TestClient):
    resp = client.get("/api/v1/pagos/1")
    assert resp.status_code == 401


def test_get_pagos_pedido_inexistente(client_user: TestClient):
    resp = client_user.get("/api/v1/pagos/999999")
    assert resp.status_code == 404


def test_get_pagos_pedido_de_otro_usuario(client_admin: TestClient, client_user: TestClient, session: Session):
    """Un usuario CLIENT no puede ver los pagos del pedido de otro usuario."""
    # Obtener el id del usuario admin
    me_resp = client_admin.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    admin_id = me_resp.json()["id"]

    pedido_id = _insertar_pedido_confirmado(session, admin_id)

    resp = client_user.get(f"/api/v1/pagos/{pedido_id}")
    assert resp.status_code == 403


def test_get_pagos_propio_pedido_vacio(client_user: TestClient, session: Session):
    """Usuario puede ver sus propios pagos (lista vacía si aún no hay intentos)."""
    me_resp = client_user.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    user_id = me_resp.json()["id"]

    pedido_id = _insertar_pedido_confirmado(session, user_id)

    resp = client_user.get(f"/api/v1/pagos/{pedido_id}")
    assert resp.status_code == 200
    assert resp.json() == []



def test_preferencia_sin_autenticacion(client: TestClient):
    resp = client.post("/api/v1/pagos/preferencia")
    assert resp.status_code == 401


def test_preferencia_sin_carrito_activo(client_user: TestClient):
    """Si el usuario no tiene carrito PENDIENTE, devuelve 404."""
    resp = client_user.post("/api/v1/pagos/preferencia")
    assert resp.status_code == 404
    assert "carrito" in resp.json()["detail"].lower()



def test_webhook_tipo_ignorado(client: TestClient):
    """Webhook con tipo distinto a 'payment' se ackea 200 y no procesa nada."""
    resp = client.post("/api/v1/pagos/webhook", json={"type": "merchant_order", "data": {"id": "123"}})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_webhook_sin_tipo(client: TestClient):
    """Webhook sin campo 'type' también se ackea 200 sin procesar."""
    resp = client.post("/api/v1/pagos/webhook", json={"data": {}})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_webhook_payment_procesa_en_background(client: TestClient, monkeypatch):
    """Webhook con type=payment ackea 200 al instante y agenda el procesamiento
    en background (no bloquea la respuesta a MercadoPago)."""
    llamados: list[str] = []
    monkeypatch.setattr(
        "app.modules.pagos.router._procesar_en_background",
        lambda payment_id: llamados.append(payment_id),
    )
    resp = client.post("/api/v1/pagos/webhook", json={"type": "payment", "data": {"id": "999"}})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert llamados == ["999"]



def test_crear_pago_sin_autenticacion(client: TestClient):
    resp = client.post("/api/v1/pagos/crear", json={"pedido_id": 1})
    assert resp.status_code == 401



from app.modules.pedidos.models import DetallePedido, Pago  
from app.modules.pagos.service import PagoService  


class _FakeSDK:
    def __init__(self, payment: dict):
        self._payment = payment

    def payment(self):
        return self

    def get(self, payment_id):
        return {"status": 200, "response": self._payment}


def _armar_pedido_mp_pendiente(session: Session, usuario_id: int, cantidad: int = 2):
    prod = Producto(
        nombre="Prod MP", descripcion="x", precio_base=Decimal("2000.00"),
        precio_sugerido=Decimal("0.00"), tipo_producto="terminado",
        stock_cantidad=50, disponible=True, tiene_alergenos=False,
    )
    session.add(prod)
    session.commit()
    session.refresh(prod)

    pedido = Pedido(
        usuario_id=usuario_id, estado_codigo="pendiente",
        forma_pago_codigo="MERCADOPAGO", subtotal=Decimal("4000.00"),
        costo_envio=Decimal("0.00"), total=Decimal("4000.00"),
    )
    session.add(pedido)
    session.commit()
    session.refresh(pedido)

    session.add(DetallePedido(
        pedido_id=pedido.id, producto_id=prod.id, cantidad=cantidad,
        nombre_snapshot="Prod MP", precio_snapshot=Decimal("2000.00"),
        subtotal_snap=Decimal("2000.00") * cantidad,
    ))
    ext_ref = f"{pedido.id}_abc12345"
    session.add(Pago(
        pedido_id=pedido.id, mp_status="pending", external_reference=ext_ref,
        idempotency_key=f"idem-{pedido.id}", transaction_amount=Decimal("4000.00"),
    ))
    session.commit()
    return pedido.id, prod.id, ext_ref


def _fake_payment(ext_ref: str, estado: str) -> dict:
    return {
        "id": 111111, "status": estado, "status_detail": "x",
        "external_reference": ext_ref, "transaction_amount": 4000,
        "payment_method_id": "visa",
    }


def test_procesar_pago_aprobado_confirma_y_descuenta_stock(client_user: TestClient, session: Session, monkeypatch):
    user_id = client_user.get("/api/v1/auth/me").json()["id"]
    pedido_id, prod_id, ext_ref = _armar_pedido_mp_pendiente(session, user_id, cantidad=2)

    monkeypatch.setattr("app.modules.pagos.service._get_sdk", lambda: _FakeSDK(_fake_payment(ext_ref, "approved")))
    resultado = PagoService(session).procesar_pago("111111")

    assert resultado["confirmado"] is True
    assert resultado["estado_codigo"] == "confirmado"
    assert session.get(Pedido, pedido_id).estado_codigo == "confirmado"
    assert session.get(Producto, prod_id).stock_cantidad == 48 


def test_procesar_pago_aprobado_es_idempotente(client_user: TestClient, session: Session, monkeypatch):
    user_id = client_user.get("/api/v1/auth/me").json()["id"]
    _pedido_id, prod_id, ext_ref = _armar_pedido_mp_pendiente(session, user_id, cantidad=2)

    monkeypatch.setattr("app.modules.pagos.service._get_sdk", lambda: _FakeSDK(_fake_payment(ext_ref, "approved")))
    svc = PagoService(session)
    svc.procesar_pago("111111")
    svc.procesar_pago("111111")  

    assert session.get(Producto, prod_id).stock_cantidad == 48 


def test_procesar_pago_rechazado_no_confirma(client_user: TestClient, session: Session, monkeypatch):
    user_id = client_user.get("/api/v1/auth/me").json()["id"]
    pedido_id, prod_id, ext_ref = _armar_pedido_mp_pendiente(session, user_id, cantidad=2)

    monkeypatch.setattr("app.modules.pagos.service._get_sdk", lambda: _FakeSDK(_fake_payment(ext_ref, "rejected")))
    resultado = PagoService(session).procesar_pago("111111")

    assert resultado["confirmado"] is False
    assert session.get(Pedido, pedido_id).estado_codigo == "pendiente"
    assert session.get(Producto, prod_id).stock_cantidad == 50  
