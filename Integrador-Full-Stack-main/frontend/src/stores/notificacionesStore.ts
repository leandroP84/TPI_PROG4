import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

export interface Notificacion {
  id: string;
  tipo: "pedido" | "pago" | "info" | "error";
  titulo: string;
  mensaje: string;
  leida: boolean;
  creadaEn: number;
}

interface NotificacionesState {
  notificaciones: Notificacion[];
  agregarNotificacion: (n: Omit<Notificacion, "id" | "leida" | "creadaEn">) => void;
  marcarLeida: (id: string) => void;
  marcarTodasLeidas: () => void;
  eliminar: (id: string) => void;
  limpiar: () => void;
  noLeidas: () => number;
}

export const useNotificacionesStore = create<NotificacionesState>()(
  persist(
    (set, get) => ({
      notificaciones: [],

      agregarNotificacion: (n) => {
        const nueva: Notificacion = {
          ...n,
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          leida: false,
          creadaEn: Date.now(),
        };
        set((s) => ({ notificaciones: [nueva, ...s.notificaciones].slice(0, 50) }));
      },

      marcarLeida: (id) =>
        set((s) => ({
          notificaciones: s.notificaciones.map((n) =>
            n.id === id ? { ...n, leida: true } : n
          ),
        })),

      marcarTodasLeidas: () =>
        set((s) => ({
          notificaciones: s.notificaciones.map((n) => ({ ...n, leida: true })),
        })),

      eliminar: (id) =>
        set((s) => ({ notificaciones: s.notificaciones.filter((n) => n.id !== id) })),

      limpiar: () => set({ notificaciones: [] }),

      noLeidas: () => get().notificaciones.filter((n) => !n.leida).length,
    }),
    {
      name: "food-store-notificaciones-v1",
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ notificaciones: s.notificaciones }),
    }
  )
);
