from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from sqlmodel import Session, text


class EstadisticasRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_ventas_periodo(self, desde: date, hasta: date, agrupacion: str = "day") -> list[dict]:
        trunc = {"day": "day", "week": "week", "month": "month"}.get(agrupacion, "day")
        rows = self._session.execute(
            text("""
                SELECT
                    DATE_TRUNC(:trunc, p.created_at)::date::text AS periodo,
                    COALESCE(SUM(p.total), 0)                    AS total_ventas,
                    COUNT(p.id)                                  AS cantidad_pedidos
                FROM pedidos p
                WHERE p.deleted_at IS NULL
                  AND p.estado_codigo != 'cancelado'
                  AND p.created_at::date BETWEEN :desde AND :hasta
                GROUP BY 1
                ORDER BY 1
            """),
            {"trunc": trunc, "desde": desde, "hasta": hasta},
        ).mappings().all()
        return [dict(r) for r in rows]

    def get_productos_top(self, limit: int = 10) -> list[dict]:
        rows = self._session.execute(
            text("""
                SELECT
                    dp.producto_id,
                    dp.nombre_snapshot  AS nombre,
                    SUM(dp.cantidad)    AS cantidad_vendida,
                    SUM(dp.subtotal_snap) AS ingresos
                FROM detalle_pedido dp
                JOIN pedidos p ON p.id = dp.pedido_id
                WHERE p.deleted_at IS NULL
                  AND p.estado_codigo != 'cancelado'
                GROUP BY dp.producto_id, dp.nombre_snapshot
                ORDER BY ingresos DESC
                LIMIT :limit
            """),
            {"limit": limit},
        ).mappings().all()
        return [dict(r) for r in rows]

    def get_pedidos_por_estado(self) -> list[dict]:
        rows = self._session.exec(
            text("""
                SELECT estado_codigo, COUNT(*) AS cantidad
                FROM pedidos
                WHERE deleted_at IS NULL
                GROUP BY estado_codigo
                ORDER BY estado_codigo
            """)
        ).mappings().all()
        return [dict(r) for r in rows]

    def get_resumen_kpis(self) -> dict:
        hoy = datetime.now(timezone.utc).date()
        inicio_mes = hoy.replace(day=1)

        ventas_hoy = self._session.execute(
            text("""
                SELECT COALESCE(SUM(total), 0) AS v
                FROM pedidos
                WHERE deleted_at IS NULL
                  AND estado_codigo != 'cancelado'
                  AND created_at::date = :hoy
            """),
            {"hoy": hoy},
        ).scalar() or Decimal("0")

        ticket = self._session.exec(
            text("""
                SELECT COALESCE(AVG(total), 0) AS v
                FROM pedidos
                WHERE deleted_at IS NULL
                  AND estado_codigo NOT IN ('cancelado', 'entregado')
            """)
        ).scalar() or Decimal("0")

        activos = self._session.exec(
            text("""
                SELECT COUNT(*) AS v
                FROM pedidos
                WHERE deleted_at IS NULL
                  AND estado_codigo NOT IN ('cancelado', 'entregado')
            """)
        ).scalar() or 0

        ingresos_mes = self._session.execute(
            text("""
                SELECT COALESCE(SUM(total), 0) AS v
                FROM pedidos
                WHERE deleted_at IS NULL
                  AND estado_codigo != 'cancelado'
                  AND created_at::date >= :inicio_mes
            """),
            {"inicio_mes": inicio_mes},
        ).scalar() or Decimal("0")

        return {
            "ventas_hoy": Decimal(str(ventas_hoy)),
            "ticket_promedio": Decimal(str(ticket)),
            "pedidos_activos": int(activos),
            "ingresos_mes_actual": Decimal(str(ingresos_mes)),
        }

    def get_ingresos_por_forma_pago(self, desde: date, hasta: date) -> list[dict]:
        rows = self._session.execute(
            text("""
                SELECT
                    p.forma_pago_codigo,
                    COALESCE(SUM(p.total), 0) AS total,
                    COUNT(p.id)               AS cantidad
                FROM pedidos p
                WHERE p.deleted_at IS NULL
                  AND p.estado_codigo != 'cancelado'
                  AND p.created_at::date BETWEEN :desde AND :hasta
                GROUP BY p.forma_pago_codigo
                ORDER BY total DESC
            """),
            {"desde": desde, "hasta": hasta},
        ).mappings().all()
        return [dict(r) for r in rows]
