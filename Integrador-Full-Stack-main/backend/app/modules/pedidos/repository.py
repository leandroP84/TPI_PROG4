from datetime import date, datetime, time, timedelta
from sqlmodel import Session, select
from sqlalchemy import func
from app.core.repository import BaseRepository
from app.modules.pedidos.models import (
    Pedido, DetallePedido, HistorialEstadoPedido,
    EstadoPedido, FormaPago, Pago,
)


def _rango_created_at(stmt, desde: date | None, hasta: date | None):
    """Aplica un filtro de rango [desde, hasta] (ambos inclusive) sobre
    Pedido.created_at. `hasta` cubre el día completo (hasta el día siguiente)."""
    if desde is not None:
        stmt = stmt.where(Pedido.created_at >= datetime.combine(desde, time.min))
    if hasta is not None:
        stmt = stmt.where(Pedido.created_at < datetime.combine(hasta + timedelta(days=1), time.min))
    return stmt


class PedidoRepository(BaseRepository[Pedido]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Pedido)

    def get_by_usuario(self, usuario_id: int, offset: int = 0, limit: int = 20) -> list[Pedido]:
        return list(self.session.exec(
            select(Pedido)
            .where(Pedido.usuario_id == usuario_id)
            .where(Pedido.deleted_at == None)
            .order_by(Pedido.created_at.desc())
            .offset(offset).limit(limit)
        ).all())

    def get_by_id_con_detalle(self, pedido_id: int) -> Pedido | None:
        return self.session.get(Pedido, pedido_id)

    def count_by_usuario(self, usuario_id: int) -> int:
        return len(self.session.exec(
            select(Pedido)
            .where(Pedido.usuario_id == usuario_id)
            .where(Pedido.deleted_at == None)
        ).all())

    def get_active(
        self, offset: int = 0, limit: int = 20, estado: str | None = None,
        desde: date | None = None, hasta: date | None = None,
    ) -> list[Pedido]:
        q = select(Pedido).where(Pedido.deleted_at == None)
        if estado:
            q = q.where(Pedido.estado_codigo == estado)
        q = _rango_created_at(q, desde, hasta)
        return list(self.session.exec(
            q.order_by(Pedido.created_at.desc()).offset(offset).limit(limit)
        ).all())

    def count(self, estado: str | None = None, desde: date | None = None, hasta: date | None = None) -> int:
        q = select(Pedido).where(Pedido.deleted_at == None)
        if estado:
            q = q.where(Pedido.estado_codigo == estado)
        q = _rango_created_at(q, desde, hasta)
        return len(self.session.exec(q).all())

    def get_reales(self, desde: date | None = None, hasta: date | None = None) -> list[Pedido]:
        """Pedidos efectivamente generados (estado != 'pendiente', no eliminados),
        del más reciente al más antiguo. Filtro opcional por rango de fechas."""
        q = (
            select(Pedido)
            .where(Pedido.deleted_at == None)
            .where(Pedido.estado_codigo != "pendiente")
        )
        q = _rango_created_at(q, desde, hasta)
        return list(self.session.exec(q.order_by(Pedido.created_at.desc())).all())

    def get_carrito_activo(self, usuario_id: int) -> Pedido | None:
        """Devuelve el carrito activo del usuario: el pedido PENDIENTE más reciente.
        El pedido permanece como carrito (editable y re-pagable) mientras está
        pendiente; se "gradúa" recién cuando un pago aprobado lo pasa a 'confirmado'
        (ahí ya no es pendiente y deja de ser carrito)."""
        return self.session.exec(
            select(Pedido)
            .where(Pedido.usuario_id == usuario_id)
            .where(Pedido.estado_codigo == "pendiente")
            .where(Pedido.deleted_at == None)
            .order_by(Pedido.created_at.desc())
        ).first()


class DetallePedidoRepository(BaseRepository[DetallePedido]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, DetallePedido)

    def get_by_pedido(self, pedido_id: int) -> list[DetallePedido]:
        return list(self.session.exec(
            select(DetallePedido).where(DetallePedido.pedido_id == pedido_id)
        ).all())

    def get_by_ids(self, pedido_id: int, producto_id: int) -> DetallePedido | None:
        return self.session.exec(
            select(DetallePedido)
            .where(DetallePedido.pedido_id == pedido_id)
            .where(DetallePedido.producto_id == producto_id)
        ).first()

    def top_vendidos(
        self,
        estados: list[str],
        desde: date | None = None,
        hasta: date | None = None,
        limit: int = 10,
    ) -> list:
        """Ranking de productos más vendidos: por producto suma cantidad e ingreso,
        considerando solo pedidos cuyo estado está en `estados` (no eliminados) y
        dentro del rango de fechas opcional. Usa el snapshot (nombre/subtotal) para
        no depender del catálogo actual. Ordenado por cantidad descendente."""
        stmt = (
            select(
                DetallePedido.producto_id,
                DetallePedido.nombre_snapshot.label("nombre"),
                func.sum(DetallePedido.cantidad).label("cantidad_vendida"),
                func.sum(DetallePedido.subtotal_snap).label("ingreso_total"),
            )
            .join(Pedido, Pedido.id == DetallePedido.pedido_id)
            .where(Pedido.deleted_at == None)
            .where(Pedido.estado_codigo.in_(estados))
        )
        stmt = _rango_created_at(stmt, desde, hasta)
        stmt = (
            stmt.group_by(DetallePedido.producto_id, DetallePedido.nombre_snapshot)
            .order_by(func.sum(DetallePedido.cantidad).desc())
            .limit(limit)
        )
        return list(self.session.exec(stmt).all())


class HistorialEstadoRepository(BaseRepository[HistorialEstadoPedido]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, HistorialEstadoPedido)

    def get_by_pedido(self, pedido_id: int) -> list[HistorialEstadoPedido]:
        return list(self.session.exec(
            select(HistorialEstadoPedido)
            .where(HistorialEstadoPedido.pedido_id == pedido_id)
            .order_by(HistorialEstadoPedido.created_at)
        ).all())


class EstadoPedidoRepository(BaseRepository[EstadoPedido]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, EstadoPedido)

    def get_by_codigo(self, codigo: str) -> EstadoPedido | None:
        return self.session.get(EstadoPedido, codigo)

    def get_all_estados(self) -> list[EstadoPedido]:
        return list(self.session.exec(
            select(EstadoPedido).order_by(EstadoPedido.orden)
        ).all())


class FormaPagoRepository(BaseRepository[FormaPago]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, FormaPago)

    def get_by_codigo(self, codigo: str) -> FormaPago | None:
        return self.session.get(FormaPago, codigo)

    def get_habilitadas(self) -> list[FormaPago]:
        return list(self.session.exec(
            select(FormaPago).where(FormaPago.habilitado == True)
        ).all())


class PagoRepository(BaseRepository[Pago]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Pago)

    def get_by_pedido(self, pedido_id: int) -> list[Pago]:
        return list(self.session.exec(
            select(Pago).where(Pago.pedido_id == pedido_id)
        ).all())

    def get_by_idempotency_key(self, key: str) -> Pago | None:
        return self.session.exec(
            select(Pago).where(Pago.idempotency_key == key)
        ).first()

    def get_by_external_reference(self, external_reference: str) -> Pago | None:
        return self.session.exec(
            select(Pago).where(Pago.external_reference == external_reference)
        ).first()
