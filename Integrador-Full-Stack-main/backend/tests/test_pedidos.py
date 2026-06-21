
import pytest
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.modules.productos.models import Producto


def _insertar_producto(session: Session) -> int:
    p = Producto(
        nombre="Pizza Test",
        descripcion="Para tests",
        precio_base=Decimal("1500.00"),
        precio_sugerido=Decimal("0.00"),
        tipo_producto="terminado",
        stock_cantidad=100,
        disponible=True,
        tiene_alergenos=False,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return p.id



def test_list_estados(client_user: TestClient):
    resp = client_user.get("/api/v1/pedidos/estados")
    assert resp.status_code == 200
    codigos = [e["codigo"] for e in resp.json()]
    assert "pendiente" in codigos
    assert "cancelado" in codigos


def test_list_formas_pago(client_user: TestClient):
    resp = client_user.get("/api/v1/pedidos/formas-pago")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1

def test_crear_pedido_exitoso(client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    resp = client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 2}],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["estado_codigo"] == "pendiente"
    assert len(data["items"]) == 1
    assert data["items"][0]["cantidad"] == 2


def test_crear_pedido_sin_items(client_user: TestClient):
    resp = client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [],
    })
    assert resp.status_code == 422


def test_crear_pedido_sin_autenticar(client: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    resp = client.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    assert resp.status_code == 401



def test_listar_mis_pedidos(client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    resp = client_user.get("/api/v1/pedidos/mis-pedidos")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


def test_avanzar_estado_admin(client_admin: TestClient, client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    # el usuario crea el pedido
    resp = client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    assert resp.status_code == 201
    pedido_id = resp.json()["id"]

    resp2 = client_admin.post(f"/api/v1/pedidos/{pedido_id}/estado", json={
        "estado_hacia": "confirmado",
    })
    assert resp2.status_code == 200
    assert resp2.json()["estado_codigo"] == "confirmado"


def test_cancelar_pedido_propio(client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    resp = client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    pedido_id = resp.json()["id"]
    resp2 = client_user.post(f"/api/v1/pedidos/{pedido_id}/estado", json={
        "estado_hacia": "cancelado",
        "motivo": "Me arrepentí",
    })
    assert resp2.status_code == 200
    assert resp2.json()["estado_codigo"] == "cancelado"


def test_admin_ve_todos_pedidos(client_admin: TestClient, client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)
    client_user.post("/api/v1/pedidos/", json={
        "forma_pago_codigo": "EFECTIVO",
        "items": [{"producto_id": prod_id, "cantidad": 1}],
    })
    resp = client_admin.get("/api/v1/pedidos/admin/todos")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


def test_user_no_puede_ver_todos_pedidos(client_user: TestClient):
    resp = client_user.get("/api/v1/pedidos/admin/todos")
    assert resp.status_code == 403



def test_vaciar_carrito_elimina_pedido_pendiente(client_user: TestClient, session: Session):
    prod_id = _insertar_producto(session)

    add = client_user.post("/api/v1/pedidos/items", json={"producto_id": prod_id, "cantidad": 1})
    assert add.status_code == 200
    assert client_user.get("/api/v1/pedidos/carrito").json() is not None

    rm = client_user.delete(f"/api/v1/pedidos/items/{prod_id}")
    assert rm.status_code == 200

    carrito = client_user.get("/api/v1/pedidos/carrito")
    assert carrito.status_code == 200
    assert carrito.json() is None
