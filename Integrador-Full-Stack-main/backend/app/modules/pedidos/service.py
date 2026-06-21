from datetime import date, datetime, timezone
from decimal import Decimal
from fastapi import HTTPException, status
from sqlmodel import Session

from app.modules.pedidos.models import (
    Pedido, DetallePedido, HistorialEstadoPedido,
)
from app.modules.pedidos.schemas import (
    PedidoCreate, PedidoPublic, PedidoConDetalle, PedidoList,
    DetallePedidoPublic, HistorialEstadoPublic,
    AvanzarEstadoRequest, EstadoPedidoPublic, FormaPagoPublic,
    AgregarItemRequest, ConfirmarCompraRequest,
    DashboardResumen, DashboardPedidoItem, TopProductoItem,
)
from app.modules.pedidos.unit_of_work import PedidoUnitOfWork

# Estados que cuentan como venta real (stock descontado): excluye pendiente y cancelado.
ESTADOS_VENTA = {"confirmado", "en_prep", "entregado"}

# mapa de transiciones válidas de la FSM (5 estados)
FSM: dict[str, list[str]] = {
    "pendiente":  ["confirmado", "cancelado"],
    "confirmado": ["en_prep",    "cancelado"],
    "en_prep":    ["entregado",  "cancelado"],
    "entregado":  [],
    "cancelado":  [],
}

# cancelar desde en_prep requiere rol especial
CANCELACION_RESTRINGIDA = {"en_prep"}

# estados desde los cuales una cancelación debe restaurar stock,
# porque el stock recién se descuenta al confirmar el pedido.
ESTADOS_CON_STOCK_DESCONTADO = {"confirmado", "en_prep"}


class PedidoService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _get_or_404(self, uow, pedido_id: int) -> Pedido:
        p = uow.pedidos.get_by_id(pedido_id)
        if not p or p.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                detail=f"Pedido id={pedido_id} no encontrado")
        return p

    def _build_detalle(self, uow, pedido: Pedido) -> PedidoConDetalle:
        items = uow.detalles.get_by_pedido(pedido.id)
        historial = uow.historial.get_by_pedido(pedido.id)
        return PedidoConDetalle(
            id=pedido.id,
            usuario_id=pedido.usuario_id,
            direccion_id=pedido.direccion_id,
            estado_codigo=pedido.estado_codigo,
            forma_pago_codigo=pedido.forma_pago_codigo,
            subtotal=pedido.subtotal,
            descuento=pedido.descuento,
            costo_envio=pedido.costo_envio,
            total=pedido.total,
            notas=pedido.notas,
            created_at=pedido.created_at,
            items=[DetallePedidoPublic.model_validate(i) for i in items],
            historial=[HistorialEstadoPublic.model_validate(h) for h in historial],
        )

    def _restaurar_stock_ingredientes(self, uow, producto_id: int, cantidad_productos: int) -> None:
        ingredientes_del_producto = uow.producto_ingredientes.get_by_producto(producto_id)
        for pi in ingredientes_del_producto:
            ingrediente = uow.ingredientes.get_by_id(pi.ingrediente_id)
            if not ingrediente:
                continue
            ingrediente.stock_cantidad += pi.cantidad * cantidad_productos
            uow.ingredientes.add(ingrediente)

    def _descontar_stock_ingredientes(self, uow, producto_id: int, cantidad_productos: int) -> None:
        """
        Por cada ingrediente del producto, descontamos del stock del ingrediente
        la cantidad usada multiplicada por cuántas unidades del producto se pidieron.

        Ej: pizza usa 200g de harina, se piden 3 pizzas → descontamos 600g de harina
        """
        ingredientes_del_producto = uow.producto_ingredientes.get_by_producto(producto_id)

        for pi in ingredientes_del_producto:
            ingrediente = uow.ingredientes.get_by_id(pi.ingrediente_id)
            if not ingrediente:
                continue

            cantidad_a_descontar = pi.cantidad * cantidad_productos

            if ingrediente.stock_cantidad < cantidad_a_descontar:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Stock insuficiente del ingrediente '{ingrediente.nombre}'. "
                        f"Disponible: {ingrediente.stock_cantidad}, "
                        f"necesario: {cantidad_a_descontar}"
                    ),
                )

            ingrediente.stock_cantidad -= cantidad_a_descontar
            uow.ingredientes.add(ingrediente)

    def create(self, data: PedidoCreate, usuario_id: int) -> PedidoConDetalle:
        with PedidoUnitOfWork(self._session) as uow:
            forma = uow.formas_pago.get_by_codigo(data.forma_pago_codigo)
            if not forma or not forma.habilitado:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                    detail=f"Forma de pago '{data.forma_pago_codigo}' no disponible")

            # Bug #7: detectar producto_id duplicado antes de procesar
            ids_en_pedido = [item.producto_id for item in data.items]
            if len(ids_en_pedido) != len(set(ids_en_pedido)):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="El pedido contiene el mismo producto más de una vez. "
                           "Usá el campo 'cantidad' para pedir más unidades del mismo producto.",
                )

            subtotal = Decimal("0.00")
            detalles = []

            for item in data.items:
                producto = uow.productos.get_by_id(item.producto_id)
                if not producto or producto.deleted_at is not None:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                        detail=f"Producto id={item.producto_id} no encontrado")
                if not producto.disponible:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Producto '{producto.nombre}' no está disponible")

                # Bug #3: para "terminado" chequeamos stock_cantidad;
                # para "elaborado" el stock lo valida _descontar_stock_ingredientes
                if producto.tipo_producto == "terminado" and producto.stock_cantidad < item.cantidad:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Stock insuficiente para '{producto.nombre}'")

                precio = Decimal(str(producto.precio_base))
                subtotal_item = precio * item.cantidad
                subtotal += subtotal_item

                # guardamos el snapshot del precio y nombre al momento de la compra
                detalles.append(DetallePedido(
                    producto_id=item.producto_id,
                    cantidad=item.cantidad,
                    nombre_snapshot=producto.nombre,
                    precio_snapshot=precio,
                    subtotal_snap=subtotal_item,
                    personalizacion=item.personalizacion,
                ))

                # Bug #3: solo descontamos stock_cantidad para productos terminados
                if producto.tipo_producto == "terminado":
                    producto.stock_cantidad -= item.cantidad
                    uow.productos.add(producto)

                # descontamos el stock de los ingredientes usados para fabricarlo
                self._descontar_stock_ingredientes(uow, item.producto_id, item.cantidad)

            costo_envio = Decimal("50.00") if data.direccion_id else Decimal("0.00")
            total = subtotal + costo_envio

            pedido = Pedido(
                usuario_id=usuario_id,
                direccion_id=data.direccion_id,
                estado_codigo="pendiente",
                forma_pago_codigo=data.forma_pago_codigo,
                subtotal=subtotal,
                descuento=Decimal("0.00"),
                costo_envio=costo_envio,
                total=total,
                notas=data.notas,
            )
            uow.pedidos.add(pedido)

            for detalle in detalles:
                detalle.pedido_id = pedido.id
                uow.detalles.add(detalle)

            # primer registro del historial, estado_desde=None porque es la creación
            uow.historial.add(HistorialEstadoPedido(
                pedido_id=pedido.id,
                estado_desde=None,
                estado_hacia="pendiente",
                usuario_id=usuario_id,
            ))

            result = self._build_detalle(uow, pedido)
        return result

    def get_by_id(self, pedido_id: int, usuario_id: int, roles: list[str]) -> PedidoConDetalle:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = self._get_or_404(uow, pedido_id)
            # un cliente solo puede ver sus propios pedidos
            if "CLIENT" in roles and "ADMIN" not in roles and "PEDIDOS" not in roles:
                if pedido.usuario_id != usuario_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                        detail="No tenés permisos para ver este pedido")
            result = self._build_detalle(uow, pedido)
        return result

    def update(self, pedido_id: int, data: "PedidoUpdate", usuario_id: int, roles: list[str]) -> PedidoConDetalle:
        if data.estado_hacia:
            return self.avanzar_estado(pedido_id, data, usuario_id=usuario_id, roles=roles)

        with PedidoUnitOfWork(self._session) as uow:
            pedido = self._get_or_404(uow, pedido_id)
            if data.notas is not None:
                if pedido.usuario_id != usuario_id and "ADMIN" not in roles and "PEDIDOS" not in roles:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="No tenés permisos para modificar este pedido",
                    )
                pedido.notas = data.notas
                pedido.updated_at = datetime.now(timezone.utc)
                uow.pedidos.add(pedido)
            result = self._build_detalle(uow, pedido)
        return result

    def list_mis_pedidos(self, usuario_id: int, offset: int, limit: int) -> PedidoList:
        with PedidoUnitOfWork(self._session) as uow:
            pedidos = uow.pedidos.get_by_usuario(usuario_id, offset=offset, limit=limit)
            total = uow.pedidos.count_by_usuario(usuario_id)
        return PedidoList(
            data=[PedidoPublic.model_validate(p) for p in pedidos],
            total=total,
        )

    def list_all(
        self, offset: int, limit: int, estado: str | None = None,
        desde: date | None = None, hasta: date | None = None,
    ) -> PedidoList:
        with PedidoUnitOfWork(self._session) as uow:
            pedidos = uow.pedidos.get_active(
                offset=offset, limit=limit, estado=estado, desde=desde, hasta=hasta
            )
            total = uow.pedidos.count(estado=estado, desde=desde, hasta=hasta)
        return PedidoList(
            data=[PedidoPublic.model_validate(p) for p in pedidos],
            total=total,
        )

    def dashboard_resumen(
        self, desde: date | None = None, hasta: date | None = None
    ) -> DashboardResumen:
        """Resumen del panel de administrador: pedidos generados, ingresos por
        ventas reales, usuarios registrados, top de productos (sobre entregados) y
        el detalle de cada pedido. Filtro opcional por rango de fechas.

        - total_pedidos: pedidos generados (estado != pendiente, incluye cancelados).
        - ingresos_total: SOLO ventas reales (confirmado/en_prep/entregado).
        - top_productos: ranking sobre pedidos ENTREGADOS."""
        with PedidoUnitOfWork(self._session) as uow:
            pedidos = uow.pedidos.get_reales(desde=desde, hasta=hasta)
            ventas = [p for p in pedidos if p.estado_codigo in ESTADOS_VENTA]
            ingresos_total = sum((p.total for p in ventas), Decimal("0.00"))
            usuarios_registrados = uow.usuarios.count_registrados()

            top_rows = uow.detalles.top_vendidos(
                estados=["entregado"], desde=desde, hasta=hasta, limit=10
            )
            top_productos = [
                TopProductoItem(
                    producto_id=r.producto_id,
                    nombre=r.nombre,
                    cantidad_vendida=int(r.cantidad_vendida or 0),
                    ingreso_total=Decimal(str(r.ingreso_total or 0)),
                )
                for r in top_rows
            ]
            items = [
                DashboardPedidoItem(
                    id=p.id,
                    usuario_id=p.usuario_id,
                    estado_codigo=p.estado_codigo,
                    forma_pago_codigo=p.forma_pago_codigo,
                    total=p.total,
                    created_at=p.created_at,
                )
                for p in pedidos
            ]
            result = DashboardResumen(
                total_pedidos=len(pedidos),
                ingresos_total=ingresos_total,
                usuarios_registrados=usuarios_registrados,
                pedidos=items,
                top_productos=top_productos,
            )
        return result

    def avanzar_estado(
        self,
        pedido_id: int,
        data: AvanzarEstadoRequest,
        usuario_id: int | None,
        roles: list[str],
    ) -> PedidoConDetalle:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = self._get_or_404(uow, pedido_id)
            estado_actual = pedido.estado_codigo
            estado_hacia = data.estado_hacia

            # validamos que la transición sea válida en la FSM
            transiciones = FSM.get(estado_actual, [])
            if estado_hacia not in transiciones:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        f"Transición inválida: '{estado_actual}' → '{estado_hacia}'. "
                        f"Transiciones permitidas: {transiciones}"
                    ),
                )

            # cancelar desde en_preparacion requiere rol especial
            if estado_actual in CANCELACION_RESTRINGIDA and estado_hacia == "cancelado":
                if "ADMIN" not in roles and "PEDIDOS" not in roles:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Solo ADMIN o PEDIDOS pueden cancelar un pedido en preparación",
                    )

            # siempre pedimos motivo al cancelar
            if estado_hacia == "cancelado" and not data.motivo:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Se requiere un motivo para cancelar el pedido",
                )

            pedido.estado_codigo = estado_hacia
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)

            # al cancelar, devolvemos stock SOLO si el pedido venía de un estado
            # que ya había descontado stock. Cancelar un pendiente no devuelve nada,
            # porque al estar pendiente nunca se descontó.
            if estado_hacia == "cancelado" and estado_actual in ESTADOS_CON_STOCK_DESCONTADO:
                items = uow.detalles.get_by_pedido(pedido.id)
                for item in items:
                    producto = uow.productos.get_by_id(item.producto_id)
                    if not producto:
                        continue
                    if producto.tipo_producto == "terminado":
                        producto.stock_cantidad += item.cantidad
                        uow.productos.add(producto)
                    self._restaurar_stock_ingredientes(uow, item.producto_id, item.cantidad)

            # registramos el cambio en el historial, que es append-only
            uow.historial.add(HistorialEstadoPedido(
                pedido_id=pedido.id,
                estado_desde=estado_actual,
                estado_hacia=estado_hacia,
                usuario_id=usuario_id,
                motivo=data.motivo,
            ))

            result = self._build_detalle(uow, pedido)
        return result

    # ── Carrito ──────────────────────────────────────────────────────────────

    def get_carrito(self, usuario_id: int) -> PedidoConDetalle | None:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_carrito_activo(usuario_id)
            if not pedido:
                return None
            result = self._build_detalle(uow, pedido)
        return result

    def agregar_item(self, data: AgregarItemRequest, usuario_id: int) -> PedidoConDetalle:
        with PedidoUnitOfWork(self._session) as uow:
            producto = uow.productos.get_by_id(data.producto_id)
            if not producto or producto.deleted_at is not None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail=f"Producto id={data.producto_id} no encontrado")
            if not producto.disponible:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                    detail=f"Producto '{producto.nombre}' no está disponible")

            pedido = uow.pedidos.get_carrito_activo(usuario_id)
            if not pedido:
                pedido = Pedido(
                    usuario_id=usuario_id,
                    estado_codigo="pendiente",
                    forma_pago_codigo="EFECTIVO",
                    subtotal=Decimal("0.00"),
                    descuento=Decimal("0.00"),
                    costo_envio=Decimal("0.00"),
                    total=Decimal("0.00"),
                )
                uow.pedidos.add(pedido)
                uow.historial.add(HistorialEstadoPedido(
                    pedido_id=pedido.id,
                    estado_desde=None,
                    estado_hacia="pendiente",
                    usuario_id=usuario_id,
                ))

            # upsert del ítem
            precio = Decimal(str(producto.precio_base))
            detalle = uow.detalles.get_by_ids(pedido.id, data.producto_id)
            if detalle:
                detalle.cantidad = data.cantidad
                detalle.precio_snapshot = precio
                detalle.subtotal_snap = precio * data.cantidad
                if data.personalizacion is not None:
                    detalle.personalizacion = data.personalizacion
            else:
                detalle = DetallePedido(
                    pedido_id=pedido.id,
                    producto_id=data.producto_id,
                    cantidad=data.cantidad,
                    nombre_snapshot=producto.nombre,
                    precio_snapshot=precio,
                    subtotal_snap=precio * data.cantidad,
                    personalizacion=data.personalizacion,
                )
            uow.detalles.add(detalle)

            # recalcular totales
            todos = uow.detalles.get_by_pedido(pedido.id)
            subtotal = sum(d.subtotal_snap for d in todos)
            pedido.subtotal = subtotal
            pedido.total = subtotal + pedido.costo_envio
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)

            result = self._build_detalle(uow, pedido)
        return result

    def eliminar_item(self, producto_id: int, usuario_id: int) -> PedidoConDetalle | None:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_carrito_activo(usuario_id)
            if not pedido:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="No hay carrito activo")
            detalle = uow.detalles.get_by_ids(pedido.id, producto_id)
            if not detalle:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="Ítem no encontrado en el carrito")

            self._session.delete(detalle)
            self._session.flush()

            todos = uow.detalles.get_by_pedido(pedido.id)
            if not todos:
                # Carrito vacío: soft-delete del pedido para no dejar un pedido
                # 'pendiente' huérfano en la base. El próximo agregar_item crea
                # un carrito nuevo.
                pedido.deleted_at = datetime.now(timezone.utc)
                uow.pedidos.add(pedido)
                return None

            subtotal = sum(d.subtotal_snap for d in todos)
            pedido.subtotal = subtotal
            pedido.total = subtotal + pedido.costo_envio
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)

            result = self._build_detalle(uow, pedido)
        return result

    def confirmar_compra(self, data: ConfirmarCompraRequest, usuario_id: int) -> PedidoConDetalle:
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_carrito_activo(usuario_id)
            if not pedido:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail="No hay carrito activo para confirmar")

            items = uow.detalles.get_by_pedido(pedido.id)
            if not items:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="El carrito está vacío")

            forma = uow.formas_pago.get_by_codigo(data.forma_pago_codigo)
            if not forma or not forma.habilitado:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                    detail=f"Forma de pago '{data.forma_pago_codigo}' no disponible")

            # validar stock y descontar
            for item in items:
                producto = uow.productos.get_by_id(item.producto_id)
                if not producto or producto.deleted_at is not None:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Producto id={item.producto_id} ya no está disponible")
                if producto.tipo_producto == "terminado" and producto.stock_cantidad < item.cantidad:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Stock insuficiente para '{producto.nombre}'")
                if producto.tipo_producto == "terminado":
                    producto.stock_cantidad -= item.cantidad
                    uow.productos.add(producto)
                self._descontar_stock_ingredientes(uow, item.producto_id, item.cantidad)

            costo_envio = Decimal("50.00") if data.direccion_id else Decimal("0.00")
            subtotal = sum(d.subtotal_snap for d in items)
            pedido.forma_pago_codigo = data.forma_pago_codigo
            pedido.direccion_id = data.direccion_id
            pedido.notas = data.notas
            pedido.costo_envio = costo_envio
            pedido.subtotal = subtotal
            pedido.total = subtotal + costo_envio
            pedido.estado_codigo = "confirmado"
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)

            uow.historial.add(HistorialEstadoPedido(
                pedido_id=pedido.id,
                estado_desde="pendiente",
                estado_hacia="confirmado",
                usuario_id=usuario_id,
            ))

            result = self._build_detalle(uow, pedido)
        return result

    def confirmar_pago_aprobado(self, pedido_id: int) -> Pedido | None:
        """Confirma un pedido tras un pago aprobado en MercadoPago. Actor = SISTEMA
        (usuario_id=None en el historial). Es la ÚNICA vía pendiente→confirmado por
        pago: descuenta el stock atómicamente recién acá (no al crear la preferencia).

        Idempotente: si el pedido no existe, no está en 'pendiente' o está vacío,
        no hace nada y devuelve None (seguro para llamarse desde el webhook y desde
        /pagos/confirmar a la vez)."""
        with PedidoUnitOfWork(self._session) as uow:
            pedido = uow.pedidos.get_by_id(pedido_id)
            if not pedido or pedido.deleted_at is not None:
                return None
            if pedido.estado_codigo != "pendiente":
                return pedido  # ya confirmado/avanzado → no repetir (idempotencia)

            items = uow.detalles.get_by_pedido(pedido.id)
            if not items:
                return None

            # validar y descontar stock (igual criterio que confirmar_compra)
            for item in items:
                producto = uow.productos.get_by_id(item.producto_id)
                if not producto or producto.deleted_at is not None:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Producto id={item.producto_id} ya no está disponible")
                if producto.tipo_producto == "terminado" and producto.stock_cantidad < item.cantidad:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                        detail=f"Stock insuficiente para '{producto.nombre}'")
                if producto.tipo_producto == "terminado":
                    producto.stock_cantidad -= item.cantidad
                    uow.productos.add(producto)
                self._descontar_stock_ingredientes(uow, item.producto_id, item.cantidad)

            pedido.forma_pago_codigo = "MERCADOPAGO"
            pedido.estado_codigo = "confirmado"
            pedido.updated_at = datetime.now(timezone.utc)
            uow.pedidos.add(pedido)

            uow.historial.add(HistorialEstadoPedido(
                pedido_id=pedido.id,
                estado_desde="pendiente",
                estado_hacia="confirmado",
                usuario_id=None,  # sistema (pago aprobado)
                motivo="Pago aprobado en Mercado Pago",
            ))
        return pedido

    def list_estados(self) -> list[EstadoPedidoPublic]:
        with PedidoUnitOfWork(self._session) as uow:
            estados = uow.estados.get_all_estados()
            result = [EstadoPedidoPublic.model_validate(e) for e in estados]
        return result

    def list_formas_pago(self) -> list[FormaPagoPublic]:
        with PedidoUnitOfWork(self._session) as uow:
            formas = uow.formas_pago.get_habilitadas()
            result = [FormaPagoPublic.model_validate(f) for f in formas]
        return result
