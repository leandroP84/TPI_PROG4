import { useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getMisPedidos } from "../api/pedidos.api";
import { usePedidoWS } from "../hooks/usePedidoWS";
import { useNotificacionesStore } from "../stores/notificacionesStore";
import { useAuthStore } from "../stores/authStore";
import type { WsEstadoEvento } from "../hooks/usePedidoWS";

const ESTADO_LABEL: Record<string, string> = {
  pendiente:  "Pendiente",
  confirmado: "Confirmado",
  en_prep:    "En preparación",
  entregado:  "Entregado",
  cancelado:  "Cancelado",
};

function PedidoListener({ pedidoId }: { pedidoId: number }) {
  const qc = useQueryClient();
  const agregarNotificacion = useNotificacionesStore((s) => s.agregarNotificacion);

  usePedidoWS(pedidoId, useCallback((evento: WsEstadoEvento) => {
    qc.invalidateQueries({ queryKey: ["mis-pedidos"] });
    const estadoCodigo = evento.estado_codigo ?? evento.estado_hacia ?? "";
    agregarNotificacion({
      tipo: "pedido",
      titulo: `Pedido #${evento.pedido_id} actualizado`,
      mensaje: `Nuevo estado: ${ESTADO_LABEL[estadoCodigo] ?? estadoCodigo}`,
    });
  }, [qc, agregarNotificacion]));

  return null;
}
export default function PedidosWSGlobal() {
  const user = useAuthStore((s) => s.user);
  const esCliente = user?.roles.includes("CLIENT") ?? false;

  const { data } = useQuery({
    queryKey: ["mis-pedidos-ws"],
    queryFn: () => getMisPedidos(0, 50),
    enabled: esCliente,
    staleTime: 60_000,
  });

  const pedidosActivos = (data?.data ?? []).filter(
    (p) => p.estadoCodigo !== "entregado" && p.estadoCodigo !== "cancelado"
  );

  if (!esCliente || pedidosActivos.length === 0) return null;

  return (
    <>
      {pedidosActivos.map((p) => (
        <PedidoListener key={p.id} pedidoId={p.id} />
      ))}
    </>
  );
}
