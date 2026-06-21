import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getMisPedidos, avanzarEstadoPedido } from "../api/pedidos.api";
import type { PedidoPublic } from "../types/pedidos";

const ESTADO_LABEL: Record<string, string> = {
  pendiente:      "Pendiente",
  confirmado:     "Confirmado",
  en_prep:    "En preparación",
  entregado:      "Entregado",
  cancelado:      "Cancelado",
};

const ESTADO_COLOR: Record<string, string> = {
  pendiente:      "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400",
  confirmado:     "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
  en_prep:    "bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-400",
  entregado:      "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
  cancelado:      "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
};

const FORMA_PAGO_LABEL: Record<string, string> = {
  MERCADOPAGO:   "Mercado Pago",
  EFECTIVO:      "Efectivo",
  TRANSFERENCIA: "Transferencia",
};

const LIMITE = 6;

function parseUtc(iso: string): Date {
  return new Date(/Z|[+-]\d{2}:\d{2}$/.test(iso) ? iso : iso + "Z");
}


export default function MisPedidosPage() {
  const [offset, setOffset] = useState(0);
  const [cancelandoId, setCancelandoId] = useState<number | null>(null);
  const [errorCancel, setErrorCancel] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["mis-pedidos", offset],
    queryFn: () => getMisPedidos(offset, LIMITE),
  });

  const cancelarMutation = useMutation({
    mutationFn: (pedidoId: number) =>
      avanzarEstadoPedido(pedidoId, {
        estadoHacia: "cancelado",
        motivo: "Cancelado por el cliente",
      }),
    onMutate: (pedidoId) => {
      setCancelandoId(pedidoId);
      setErrorCancel(null);
    },
    onSettled: () => setCancelandoId(null),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["mis-pedidos"] });
    },
    onError: (e: any) => {
      setErrorCancel(e?.detail ?? e?.message ?? "No se pudo cancelar el pedido.");
    },
  });

  const handleCancelar = (pedidoId: number) => {
    if (window.confirm(`¿Seguro que querés cancelar el pedido #${pedidoId}? Esta acción no se puede deshacer.`)) {
      cancelarMutation.mutate(pedidoId);
    }
  };

  const pedidos = data?.data ?? [];
  const total = data?.total ?? 0;
  const totalPaginas = Math.ceil(total / LIMITE);
  const paginaActual = Math.floor(offset / LIMITE) + 1;

  const pedidosActivos = pedidos.filter(
    (p) => p.estadoCodigo !== "entregado" && p.estadoCodigo !== "cancelado"
  );

  return (
    <div className="w-full p-4 md:p-6">
      <div className="flex items-center justify-between mb-6 flex-wrap gap-2">
        <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
          Mis Pedidos
        </h1>
        {pedidosActivos.length > 0 && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400">
            <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
            Actualizaciones en tiempo real
          </span>
        )}
      </div>

      {isLoading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="bg-white dark:bg-[#1c1c1e] rounded-xl border border-gray-100 dark:border-[#3a3a3c] p-5 animate-pulse">
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-2 flex-1">
                  <div className="h-5 bg-gray-200 dark:bg-[#3a3a3c] rounded w-32" />
                  <div className="h-3 bg-gray-200 dark:bg-[#3a3a3c] rounded w-48" />
                </div>
                <div className="h-6 bg-gray-200 dark:bg-[#3a3a3c] rounded-full w-24" />
              </div>
              <div className="mt-4 flex justify-between">
                <div className="h-4 bg-gray-200 dark:bg-[#3a3a3c] rounded w-36" />
                <div className="h-6 bg-gray-200 dark:bg-[#3a3a3c] rounded w-20" />
              </div>
            </div>
          ))}
        </div>
      )}

      {isError && (
        <p className="text-center text-red-500 py-12">
          Error al cargar los pedidos.
        </p>
      )}

      {!isLoading && !isError && pedidos.length === 0 && (
        <div className="text-center py-16">
          <p className="text-gray-500 dark:text-gray-400 text-lg">
            Todavía no realizaste ningún pedido.
          </p>
        </div>
      )}

      {pedidos.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {pedidos.map((pedido: PedidoPublic) => (
            <div
              key={pedido.id}
              className="bg-white dark:bg-[#1c1c1e] rounded-xl shadow-sm border border-gray-100 dark:border-[#3a3a3c] p-5"
            >
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div>
                  <p className="text-lg font-bold text-gray-900 dark:text-white">
                    Pedido #{pedido.id}
                  </p>
                  <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5">
                    {parseUtc(pedido.creadoEn).toLocaleString("es-AR", {
                      day: "2-digit", month: "long", year: "numeric",
                      hour: "2-digit", minute: "2-digit",
                    })}
                  </p>
                </div>
                <span className={`px-3 py-1 rounded-full text-xs font-semibold ${ESTADO_COLOR[pedido.estadoCodigo] ?? "bg-gray-100 text-gray-700"}`}>
                  {ESTADO_LABEL[pedido.estadoCodigo] ?? pedido.estadoCodigo}
                </span>
              </div>

              <div className="mt-4 flex items-center justify-between flex-wrap gap-2 text-sm text-gray-600 dark:text-gray-400">
                <span>
                  Forma de pago:{" "}
                  <span className="font-medium text-gray-900 dark:text-white">
                    {FORMA_PAGO_LABEL[pedido.formaPagoCodigo] ?? pedido.formaPagoCodigo}
                  </span>
                </span>
                <span className="text-lg font-bold text-gray-900 dark:text-white">
                  ${Number(pedido.total).toFixed(2)}
                </span>
              </div>

              {pedido.estadoCodigo === "pendiente" && (
                <div className="mt-4 pt-4 border-t border-gray-100 dark:border-[#3a3a3c]">
                  <button
                    onClick={() => handleCancelar(pedido.id)}
                    disabled={cancelandoId === pedido.id}
                    className="w-full px-4 py-2 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 dark:bg-red-900/20 dark:hover:bg-red-900/30 dark:text-red-400 text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  >
                    {cancelandoId === pedido.id ? "Cancelando..." : "Cancelar pedido"}
                  </button>
                  {errorCancel && cancelandoId === null && (
                    <p className="text-xs text-red-600 dark:text-red-400 mt-2">{errorCancel}</p>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {totalPaginas > 1 && (
        <div className="flex items-center justify-center gap-3 mt-8">
          <button
            onClick={() => setOffset(Math.max(0, offset - LIMITE))}
            disabled={offset === 0}
            className="px-4 py-2 rounded-lg bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] text-sm font-medium disabled:opacity-40 hover:bg-gray-50 dark:hover:bg-[#2c2c2e] transition-colors"
          >
            Anterior
          </button>
          <span className="text-sm text-gray-600 dark:text-gray-400">
            Página {paginaActual} de {totalPaginas}
          </span>
          <button
            onClick={() => setOffset(offset + LIMITE)}
            disabled={paginaActual >= totalPaginas}
            className="px-4 py-2 rounded-lg bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] text-sm font-medium disabled:opacity-40 hover:bg-gray-50 dark:hover:bg-[#2c2c2e] transition-colors"
          >
            Siguiente
          </button>
        </div>
      )}
    </div>
  );
}
