
import pytest
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.modules.productos.models import Producto


def _insertar_producto(session: Session) -> int:
    p = Producto(
        nombre="WS Prod", descripcion="x", precio_base=Decimal("1000.00"),
        precio_sugerido=Decimal("0.00"), tipo_producto="terminado",
        stock_cantidad=100, disponible=True, tiene_alergenos=False,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return p.id


def test_ws_rechaza_token_invalido(client_admin: TestClient, engine, monkeypatch):
    monkeypatch.setattr("app.modules.ws.router.engine", engine)
    with pytest.raises(Exception):
        with client_admin.websocket_connect("/ws/pedidos?token=token_invalido") as ws:
            ws.receive_text()


def test_ws_admin_recibe_cambio_de_estado(
    client_admin: TestClient, client_user: TestClient, session: Session, engine, monkeypatch
):
    monkeypatch.setattr("app.modules.ws.router.engine", engine)

    token = client_admin.cookies.get("ws_token")
    assert token, "no se obtuvo ws_token tras el login admin"

    prod_id = _insertar_producto(session)
    r = client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    assert r.status_code == 201
    pedido_id = r.json()["id"]

    with client_admin.websocket_connect(f"/ws/pedidos?token={token}") as ws:
        resp = client_admin.post(
            f"/api/v1/pedidos/{pedido_id}/estado", json={"estado_hacia": "confirmado"}
        )
        assert resp.status_code == 200
        evento = ws.receive_json()
        assert evento["pedido_id"] == pedido_id
        assert evento["estado_codigo"] == "confirmado"
