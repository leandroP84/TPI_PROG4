import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlmodel import select

from app.core.database import SessionLocal
from app.modules.usuarios.models import Usuario
from app.modules.productos.models import Producto
from app.modules.pedidos.models import Pedido, DetallePedido, HistorialEstadoPedido

random.seed(42)  

ESTADOS = ["confirmado", "en_prep", "entregado", "cancelado"]
ESTADO_WEIGHTS = [22, 18, 50, 10] 
FORMAS = ["MERCADOPAGO", "EFECTIVO", "TRANSFERENCIA"]
FORMA_WEIGHTS = [60, 25, 15]


def main(n: int = 120) -> None:
    with SessionLocal() as s:
        usuario_ids = [u.id for u in s.exec(select(Usuario).where(Usuario.deleted_at == None)).all()]
        productos = s.exec(select(Producto).where(Producto.deleted_at == None)).all()
        if not usuario_ids or not productos:
            print("Faltan usuarios o productos: corré el seed base primero (arrancá el backend).")
            return

        ahora = datetime.now(timezone.utc)
        creados = 0
        for _ in range(n):
            estado = random.choices(ESTADOS, weights=ESTADO_WEIGHTS)[0]
            forma = random.choices(FORMAS, weights=FORMA_WEIGHTS)[0]
            created = ahora - timedelta(
                days=random.randint(0, 89),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            usuario_id = random.choice(usuario_ids)

            items = random.sample(productos, k=min(len(productos), random.randint(1, 4)))
            subtotal = Decimal("0.00")
            detalles = []
            for prod in items:
                cant = random.randint(1, 5)
                precio = Decimal(str(prod.precio_base))
                sub = precio * cant
                subtotal += sub
                detalles.append((prod, cant, precio, sub))

            costo_envio = Decimal("0.00") if forma == "EFECTIVO" else Decimal("50.00")
            total = subtotal + costo_envio

            pedido = Pedido(
                usuario_id=usuario_id,
                estado_codigo=estado,
                forma_pago_codigo=forma,
                subtotal=subtotal,
                descuento=Decimal("0.00"),
                costo_envio=costo_envio,
                total=total,
                created_at=created,
                updated_at=created,
            )
            s.add(pedido)
            s.flush()

            for prod, cant, precio, sub in detalles:
                s.add(DetallePedido(
                    pedido_id=pedido.id,
                    producto_id=prod.id,
                    cantidad=cant,
                    nombre_snapshot=prod.nombre,
                    precio_snapshot=precio,
                    subtotal_snap=sub,
                    created_at=created,
                ))

            s.add(HistorialEstadoPedido(
                pedido_id=pedido.id, estado_desde=None, estado_hacia="pendiente",
                usuario_id=usuario_id, created_at=created,
            ))
            s.add(HistorialEstadoPedido(
                pedido_id=pedido.id, estado_desde="pendiente", estado_hacia=estado,
                usuario_id=None, created_at=created,
            ))
            creados += 1

        s.commit()
        print(f"Seed demo: {creados} pedidos creados (estados {ESTADOS}).")


if __name__ == "__main__":
    cantidad = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    main(cantidad)
