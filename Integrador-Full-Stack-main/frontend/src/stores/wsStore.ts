import { create } from "zustand";

type WsStatus = "disconnected" | "connecting" | "connected" | "error" | "reconnecting";

interface WsMessage {
  type: string;
  payload: unknown;
  timestamp: number;
}

interface WsState {
  status: WsStatus;
  pedidoId: number | null;
  lastMessage: WsMessage | null;
  error: string | null;

  adminSocket: WebSocket | null;
  pedidoSocket: WebSocket | null;

  connectAdmin: (token: string) => void;
  connectPedido: (pedidoId: number, token: string) => void;
  disconnectAdmin: () => void;
  disconnectPedido: () => void;
  disconnectAll: () => void;
  _setLastMessage: (msg: WsMessage) => void;
}

const WS_BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000")
  .replace(/\/api\/v1$/, "")
  .replace(/^http/, "ws");

const MAX_RETRIES = 10;
const BASE_DELAY_MS = 1000;
const MAX_DELAY_MS = 30000;

function backoffDelay(attempt: number): number {
  return Math.min(BASE_DELAY_MS * 2 ** attempt, MAX_DELAY_MS);
}

type ChannelKind = "admin" | "pedido";
interface ChannelMeta {
  attempts: number;
  timer: ReturnType<typeof setTimeout> | null;
  manualClose: boolean;
  token: string | null;
  pedidoId: number | null;
}
const channels: Record<ChannelKind, ChannelMeta> = {
  admin:  { attempts: 0, timer: null, manualClose: false, token: null, pedidoId: null },
  pedido: { attempts: 0, timer: null, manualClose: false, token: null, pedidoId: null },
};

function clearTimer(kind: ChannelKind) {
  if (channels[kind].timer) {
    clearTimeout(channels[kind].timer);
    channels[kind].timer = null;
  }
}

export const useWsStore = create<WsState>()((set, get) => {
  function buildSocket(
    kind: ChannelKind,
    url: string,
  ): WebSocket {
    const ws = new WebSocket(url);

    ws.onopen = () => {
      channels[kind].attempts = 0; 
      set({ status: "connected", error: null });
    };

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data as string);
        get()._setLastMessage({ type: data.type ?? "message", payload: data, timestamp: Date.now() });
      } catch {
        get()._setLastMessage({ type: "raw", payload: e.data, timestamp: Date.now() });
      }
    };

    ws.onerror = () => {
      set({ status: "error", error: "WebSocket error" });
    };

    ws.onclose = () => {
      if (kind === "admin") set({ adminSocket: null });
      else set({ pedidoSocket: null });

      if (channels[kind].manualClose) {
        set({ status: "disconnected" });
        return;
      }

      const meta = channels[kind];
      if (meta.attempts >= MAX_RETRIES) {
        set({ status: "error", error: "No se pudo restablecer la conexión en tiempo real." });
        return;
      }
      const delay = backoffDelay(meta.attempts);
      meta.attempts += 1;
      set({ status: "reconnecting" });
      meta.timer = setTimeout(() => {
        if (kind === "admin" && meta.token) {
          get().connectAdmin(meta.token);
        } else if (kind === "pedido" && meta.token && meta.pedidoId != null) {
          get().connectPedido(meta.pedidoId, meta.token);
        }
      }, delay);
    };

    return ws;
  }

  return {
    status: "disconnected",
    pedidoId: null,
    lastMessage: null,
    error: null,
    adminSocket: null,
    pedidoSocket: null,

    _setLastMessage: (msg) => set({ lastMessage: msg }),

    connectAdmin: (token) => {
      const prev = get().adminSocket;
      if (prev) {
        prev.onclose = null;
        prev.close();
      }
      clearTimer("admin");
      channels.admin.manualClose = false;
      channels.admin.token = token;

      set({ status: get().status === "reconnecting" ? "reconnecting" : "connecting", error: null });
      const ws = buildSocket("admin", `${WS_BASE}/api/v1/ws/pedidos?token=${token}`);
      set({ adminSocket: ws });
    },

    connectPedido: (pedidoId, token) => {
      const prev = get().pedidoSocket;
      if (prev) {
        prev.onclose = null;
        prev.close();
      }
      clearTimer("pedido");
      channels.pedido.manualClose = false;
      channels.pedido.token = token;
      channels.pedido.pedidoId = pedidoId;

      set({ status: get().status === "reconnecting" ? "reconnecting" : "connecting", pedidoId, error: null });
      const ws = buildSocket("pedido", `${WS_BASE}/api/v1/ws/pedidos/${pedidoId}?token=${token}`);
      set({ pedidoSocket: ws });
    },

    disconnectAdmin: () => {
      channels.admin.manualClose = true;
      channels.admin.attempts = 0;
      channels.admin.token = null;
      clearTimer("admin");
      const { adminSocket } = get();
      if (adminSocket) {
        adminSocket.onclose = null;
        adminSocket.close();
      }
      set({ adminSocket: null, status: "disconnected" });
    },

    disconnectPedido: () => {
      channels.pedido.manualClose = true;
      channels.pedido.attempts = 0;
      channels.pedido.token = null;
      channels.pedido.pedidoId = null;
      clearTimer("pedido");
      const { pedidoSocket } = get();
      if (pedidoSocket) {
        pedidoSocket.onclose = null;
        pedidoSocket.close();
      }
      set({ pedidoSocket: null, pedidoId: null, status: "disconnected" });
    },

    disconnectAll: () => {
      get().disconnectAdmin();
      get().disconnectPedido();
    },
  };
});
