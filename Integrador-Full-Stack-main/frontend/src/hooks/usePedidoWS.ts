import { useEffect, useRef, useState } from "react";
import { useAuthStore } from "../stores/authStore";

const WS_BASE = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000";

export interface WsEstadoEvento {
  pedido_id: number;
  estado_codigo?: string;   
  estado_hacia?: string;  
  estado_desde?: string | null;
  usuario_id?: number | null;
  motivo?: string | null;
  timestamp: string;
}

export function usePedidoWS(
  pedidoId: number | null | undefined,
  onEstadoCambiado: (evento: WsEstadoEvento) => void,
): { connected: boolean } {
  const user = useAuthStore((s) => s.user);
  const cbRef = useRef(onEstadoCambiado);
  cbRef.current = onEstadoCambiado;
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!pedidoId || !user) return;

    let ws: WebSocket | null = null;
    let retryTimeout: ReturnType<typeof setTimeout> | null = null;
    let destroyed = false;

    const connect = () => {
      if (destroyed) return;

      const token = getCookieValue("ws_token");
      if (!token) {
        retryTimeout = setTimeout(connect, 1000);
        return;
      }

      ws = new WebSocket(`${WS_BASE}/ws/pedidos/${pedidoId}?token=${token}`);

      ws.onopen = () => setConnected(true);

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as WsEstadoEvento;
          cbRef.current(data);
        } catch {
        }
      };

      ws.onclose = (ev) => {
        setConnected(false);
        if (destroyed) return;
        if (ev.code === 4401) return;
        retryTimeout = setTimeout(connect, 5000);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      destroyed = true;
      setConnected(false);
      if (retryTimeout) clearTimeout(retryTimeout);
      ws?.close();
    };
  }, [pedidoId, user]);

  return { connected };
}

export function usePedidosAdminWS(
  onEstadoCambiado: (evento: WsEstadoEvento) => void,
): { connected: boolean } {
  const user = useAuthStore((s) => s.user);
  const cbRef = useRef(onEstadoCambiado);
  cbRef.current = onEstadoCambiado;
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!user?.roles.some((r) => ["ADMIN", "PEDIDOS"].includes(r))) return;

    let ws: WebSocket | null = null;
    let retryTimeout: ReturnType<typeof setTimeout> | null = null;
    let destroyed = false;

    const connect = () => {
      if (destroyed) return;
      const token = getCookieValue("ws_token");
      if (!token) {
        retryTimeout = setTimeout(connect, 1000);
        return;
      }

      ws = new WebSocket(`${WS_BASE}/ws/pedidos?token=${token}`);

      ws.onopen = () => setConnected(true);

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as WsEstadoEvento;
          cbRef.current(data);
        } catch { /* ignorar */ }
      };

      ws.onclose = (ev) => {
        setConnected(false);
        if (destroyed || ev.code === 4401 || ev.code === 4403) return;
        retryTimeout = setTimeout(connect, 5000);
      };

      ws.onerror = () => ws?.close();
    };

    connect();

    return () => {
      destroyed = true;
      setConnected(false);
      if (retryTimeout) clearTimeout(retryTimeout);
      ws?.close();
    };
  }, [user]);

  return { connected };
}

function getCookieValue(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}
