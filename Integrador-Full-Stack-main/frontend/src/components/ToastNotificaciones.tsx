import { useEffect, useRef } from "react";
import { useNotificacionesStore } from "../stores/notificacionesStore";

const TIPO_ICON: Record<string, string> = {
  pedido: "📦",
  pago:   "💳",
  info:   "ℹ️",
  error:  "❌",
};

const TIPO_COLOR: Record<string, string> = {
  pedido: "border-blue-400 dark:border-blue-500",
  pago:   "border-green-400 dark:border-green-500",
  info:   "border-gray-400 dark:border-gray-500",
  error:  "border-red-400 dark:border-red-500",
};

export default function ToastNotificaciones() {
  const notificaciones = useNotificacionesStore((s) => s.notificaciones);
  const marcarLeida   = useNotificacionesStore((s) => s.marcarLeida);
  const eliminar      = useNotificacionesStore((s) => s.eliminar);

  const visibles = notificaciones.filter((n) => !n.leida).slice(0, 3);

  const timers = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  useEffect(() => {
    visibles.forEach((n) => {
      if (!timers.current.has(n.id)) {
        const t = setTimeout(() => {
          marcarLeida(n.id);
          timers.current.delete(n.id);
        }, 5000);
        timers.current.set(n.id, t);
      }
    });

    timers.current.forEach((t, id) => {
      if (!visibles.find((n) => n.id === id)) {
        clearTimeout(t);
        timers.current.delete(id);
      }
    });
  }, [visibles, marcarLeida]);

  if (visibles.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {visibles.map((n) => (
        <div
          key={n.id}
          className={`pointer-events-auto bg-white dark:bg-[#1c1c1e] border-l-4 ${TIPO_COLOR[n.tipo]} rounded-xl shadow-lg px-4 py-3 flex items-start gap-3 animate-slide-in`}
        >
          <span className="text-xl leading-none mt-0.5">{TIPO_ICON[n.tipo]}</span>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-semibold text-gray-900 dark:text-white truncate">{n.titulo}</p>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">{n.mensaje}</p>
          </div>
          <button
            onClick={() => { marcarLeida(n.id); eliminar(n.id); }}
            className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 flex-shrink-0 text-lg leading-none"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
