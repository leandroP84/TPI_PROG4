from datetime import date, timedelta
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.core.database import get_session
from app.core.deps import require_role
from app.modules.usuarios.models import UsuarioPublic
from app.modules.estadisticas.service import EstadisticasService
from app.modules.estadisticas.schemas import (
    ResumenResponse,
    VentasPeriodoItem,
    ProductoTopItem,
    PedidosEstadoItem,
    IngresosFormaPagoItem,
)

router = APIRouter()


def get_service(session: Annotated[Session, Depends(get_session)]) -> EstadisticasService:
    return EstadisticasService(session)


def _default_desde() -> date:
    return date.today() - timedelta(days=29)


@router.get("/resumen", response_model=ResumenResponse, response_model_by_alias=True)
def get_resumen(
    svc: Annotated[EstadisticasService, Depends(get_service)],
    _: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
):
    """KPIs del negocio: ventas hoy, ticket promedio, pedidos activos, ingresos del mes."""
    return svc.get_resumen()


@router.get("/ventas", response_model=list[VentasPeriodoItem], response_model_by_alias=True)
def get_ventas(
    svc: Annotated[EstadisticasService, Depends(get_service)],
    _: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    desde: date = Query(default_factory=_default_desde),
    hasta: date = Query(default_factory=date.today),
    agrupacion: str = Query(default="day", pattern="^(day|week|month)$"),
):
    """Ventas agrupadas por período. agrupacion: day | week | month."""
    return svc.get_ventas_periodo(desde, hasta, agrupacion)


@router.get("/productos-top", response_model=list[ProductoTopItem], response_model_by_alias=True)
def get_productos_top(
    svc: Annotated[EstadisticasService, Depends(get_service)],
    _: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    limit: int = Query(default=10, ge=1, le=50),
):
    """Top productos por ingresos (excluye pedidos cancelados)."""
    return svc.get_productos_top(limit)


@router.get("/pedidos-por-estado", response_model=list[PedidosEstadoItem], response_model_by_alias=True)
def get_pedidos_por_estado(
    svc: Annotated[EstadisticasService, Depends(get_service)],
    _: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
):
    """Distribución de pedidos por estado actual."""
    return svc.get_pedidos_por_estado()


@router.get("/ingresos", response_model=list[IngresosFormaPagoItem], response_model_by_alias=True)
def get_ingresos(
    svc: Annotated[EstadisticasService, Depends(get_service)],
    _: Annotated[UsuarioPublic, Depends(require_role(["ADMIN"]))],
    desde: date = Query(default_factory=_default_desde),
    hasta: date = Query(default_factory=date.today),
):
    """Ingresos por forma de pago en el período (excluye cancelados)."""
    return svc.get_ingresos_por_forma_pago(desde, hasta)
