from decimal import Decimal
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ResumenResponse(_CamelModel):
    ventas_hoy: Decimal
    ticket_promedio: Decimal
    pedidos_activos: int
    ingresos_mes_actual: Decimal


class VentasPeriodoItem(_CamelModel):
    periodo: str
    total_ventas: Decimal
    cantidad_pedidos: int


class ProductoTopItem(_CamelModel):
    producto_id: int
    nombre: str
    cantidad_vendida: int
    ingresos: Decimal


class PedidosEstadoItem(_CamelModel):
    estado_codigo: str
    cantidad: int


class IngresosFormaPagoItem(_CamelModel):
    forma_pago_codigo: str
    total: Decimal
    cantidad: int
