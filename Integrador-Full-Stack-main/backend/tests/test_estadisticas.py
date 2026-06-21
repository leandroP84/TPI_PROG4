
import pytest
from decimal import Decimal
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.modules.productos.models import Producto
from app.modules.pedidos.models import Pedido, DetallePedido


def _insertar_producto(session: Session, precio: Decimal = Decimal("1000.00")) -> int:
    p = Producto(
        nombre="Producto Stats",
        precio_base=precio,
        precio_sugerido=Decimal("0.00"),
        tipo_producto="terminado",
        stock_cantidad=999,
        disponible=True,
        tiene_alergenos=False,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return p.id


def _insertar_pedido(session: Session, usuario_id: int, producto_id: int, estado: str, cantidad: int = 1) -> int:
    precio = Decimal("1000.00")
    subtotal = precio * cantidad
    p = Pedido(
        usuario_id=usuario_id,
        estado_codigo=estado,
        forma_pago_codigo="EFECTIVO",
        subtotal=subtotal,
        descuento=Decimal("0.00"),
        costo_envio=Decimal("50.00"),
        total=subtotal + Decimal("50.00"),
    )
    session.add(p)
    session.flush()
    d = DetallePedido(
        pedido_id=p.id,
        producto_id=producto_id,
        cantidad=cantidad,
        nombre_snapshot="Producto Stats",
        precio_snapshot=precio,
        subtotal_snap=subtotal,
    )
    session.add(d)
    session.commit()
    return p.id


def _get_admin_id(session: Session) -> int:
    from sqlmodel import select
    from app.modules.usuarios.models import Usuario
    user = session.exec(select(Usuario).where(Usuario.email == "admin@test.com")).first()
    return user.id


def test_resumen_requiere_admin(client_user: TestClient):
    resp = client_user.get("/api/v1/estadisticas/resumen")
    assert resp.status_code == 403


def test_resumen_sin_autenticar(client: TestClient):
    resp = client.get("/api/v1/estadisticas/resumen")
    assert resp.status_code == 401


def test_resumen_estructura(client_admin: TestClient, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (DATE_TRUNC, ::date)")
    resp = client_admin.get("/api/v1/estadisticas/resumen")
    assert resp.status_code == 200
    data = resp.json()
    for campo in ("ventasHoy", "ticketPromedio", "pedidosActivos", "ingresosMesActual"):
        assert campo in data, f"Falta campo '{campo}' en resumen"


def test_resumen_pedidos_activos(client_admin: TestClient, session: Session, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (::date)")
    uid = _get_admin_id(session)
    pid = _insertar_producto(session)
    _insertar_pedido(session, uid, pid, "pendiente")
    _insertar_pedido(session, uid, pid, "confirmado")
    _insertar_pedido(session, uid, pid, "cancelado")

    resp = client_admin.get("/api/v1/estadisticas/resumen")
    assert resp.status_code == 200
    # cancelado no cuenta como activo
    assert resp.json()["pedidosActivos"] >= 2



def test_ventas_estructura(client_admin: TestClient, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (DATE_TRUNC)")
    resp = client_admin.get("/api/v1/estadisticas/ventas")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_ventas_excluye_cancelados(client_admin: TestClient, session: Session, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (DATE_TRUNC, ::date)")
    uid = _get_admin_id(session)
    pid = _insertar_producto(session)
    _insertar_pedido(session, uid, pid, "entregado", cantidad=1)
    _insertar_pedido(session, uid, pid, "cancelado", cantidad=10)

    desde = (date.today() - timedelta(days=1)).isoformat()
    hasta = (date.today() + timedelta(days=1)).isoformat()
    resp = client_admin.get(f"/api/v1/estadisticas/ventas?desde={desde}&hasta={hasta}")
    assert resp.status_code == 200
    items = resp.json()
    total_vendido = sum(float(i["totalVentas"]) for i in items)
    assert total_vendido == pytest.approx(1050.0, abs=1.0)



def test_productos_top_estructura(client_admin: TestClient, session: Session, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL")
    uid = _get_admin_id(session)
    pid = _insertar_producto(session)
    _insertar_pedido(session, uid, pid, "entregado", cantidad=3)

    resp = client_admin.get("/api/v1/estadisticas/productos-top")
    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)
    if items:
        for campo in ("productoId", "nombre", "cantidadVendida", "ingresos"):
            assert campo in items[0]


def test_pedidos_por_estado(client_admin: TestClient, session: Session, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL")
    uid = _get_admin_id(session)
    pid = _insertar_producto(session)
    _insertar_pedido(session, uid, pid, "pendiente")

    resp = client_admin.get("/api/v1/estadisticas/pedidos-por-estado")
    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)
    codigos = [i["estadoCodigo"] for i in items]
    assert "pendiente" in codigos


def test_ingresos_estructura(client_admin: TestClient, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (::date)")
    resp = client_admin.get("/api/v1/estadisticas/ingresos")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_ingresos_excluye_cancelados(client_admin: TestClient, session: Session, is_sqlite: bool):
    if is_sqlite:
        pytest.skip("Requiere PostgreSQL (::date)")
    uid = _get_admin_id(session)
    pid = _insertar_producto(session)
    _insertar_pedido(session, uid, pid, "entregado")
    _insertar_pedido(session, uid, pid, "cancelado")

    desde = (date.today() - timedelta(days=1)).isoformat()
    hasta = (date.today() + timedelta(days=1)).isoformat()
    resp = client_admin.get(f"/api/v1/estadisticas/ingresos?desde={desde}&hasta={hasta}")
    assert resp.status_code == 200
    items = resp.json()
    efectivo = next((i for i in items if i["formaPagoCodigo"] == "EFECTIVO"), None)
    if efectivo:
        assert float(efectivo["cantidad"]) == 1
