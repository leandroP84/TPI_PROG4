from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlmodel import SQLModel


class CrearPagoRequest(SQLModel):
    pedido_id: int


class CrearPreferenciaRequest(SQLModel):
    # Dirección de entrega elegida en el checkout (opcional: sin dirección = retiro).
    direccion_id: Optional[int] = None


class CrearPagoResponse(SQLModel):
    preference_id: str
    init_point: str
    sandbox_init_point: Optional[str] = None


class ConfirmarPagoRequest(SQLModel):
    payment_id: Optional[str] = None


class ConfirmarPagoResponse(SQLModel):
    pedido_id: int
    estado_codigo: Optional[str] = None
    mp_status: str
    confirmado: bool


class PagoPublic(SQLModel):
    id: int
    pedido_id: int
    mp_payment_id: Optional[int] = None
    mp_status: str
    mp_status_detail: Optional[str] = None
    external_reference: str
    transaction_amount: Decimal
    payment_method_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
