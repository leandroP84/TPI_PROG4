import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { PedidoConDetalle } from "../types/pedidos";

interface CartItem {
  producto_id: number;
  nombre: string;
  cantidad: number;
  precio_unitario: number;
  subtotal: number;
  personalizacion?: number[];
}

interface CartStore {
  carrito: PedidoConDetalle | null;
  items: CartItem[];
  subtotal: number;
  costoEnvio: number;
  total: number;
  isLoading: boolean;

  setCarrito: (carrito: PedidoConDetalle | null) => void;
  addItem: (item: CartItem) => void;
  updateItem: (productoId: number, cantidad: number) => void;
  removeItem: (productoId: number) => void;
  clearCart: () => void;
  setCostoEnvio: (costo: number) => void;
  setIsLoading: (loading: boolean) => void;
  recalcular: () => void;
}

export const useCartStore = create<CartStore>()(
  persist(
    (set, get) => ({
      carrito: null,
      items: [],
      subtotal: 0,
      costoEnvio: 50,
      total: 0,
      isLoading: false,

      setCarrito: (carrito) => {
        if (carrito) {
          const items: CartItem[] = carrito.items.map((item) => {
            const precio = Number(item.precioSnapshot) || 0;
            const cantidad = Number(item.cantidad) || 0;
            return {
              producto_id: item.productoId,
              nombre: item.nombreSnapshot,
              cantidad,
              precio_unitario: precio,
              subtotal: precio * cantidad,
              personalizacion: item.personalizacion ?? undefined,
            };
          });
          const subtotal = items.reduce((sum, i) => sum + i.subtotal, 0);
          const costoEnvio = Number(carrito.costoEnvio) || 0;
          set({ carrito, items, subtotal, costoEnvio, total: subtotal + costoEnvio });
        } else {
          set({ carrito: null, items: [], subtotal: 0, costoEnvio: 50, total: 0 });
        }
      },

      addItem: (newItem) => {
        const { items } = get();
        const idx = items.findIndex((i) => i.producto_id === newItem.producto_id);
        let updatedItems: CartItem[];
        if (idx > -1) {
          updatedItems = [...items];
          updatedItems[idx].cantidad += newItem.cantidad;
          updatedItems[idx].subtotal = updatedItems[idx].precio_unitario * updatedItems[idx].cantidad;
        } else {
          updatedItems = [...items, {
            ...newItem,
            precio_unitario: Number(newItem.precio_unitario) || 0,
            cantidad: Number(newItem.cantidad) || 1,
            subtotal: Number(newItem.subtotal) || 0,
          }];
        }
        set({ items: updatedItems });
        get().recalcular();
      },

      updateItem: (productoId, cantidad) => {
        const updatedItems = get().items.map((i) =>
          i.producto_id === productoId
            ? { ...i, cantidad: Math.max(1, cantidad), subtotal: i.precio_unitario * Math.max(1, cantidad) }
            : i
        );
        set({ items: updatedItems });
        get().recalcular();
      },

      removeItem: (productoId) => {
        set({ items: get().items.filter((i) => i.producto_id !== productoId) });
        get().recalcular();
      },

      clearCart: () => set({ carrito: null, items: [], subtotal: 0, costoEnvio: 50, total: 0 }),

      setCostoEnvio: (costo) => { set({ costoEnvio: costo }); get().recalcular(); },

      setIsLoading: (loading) => set({ isLoading: loading }),

      recalcular: () => {
        const { items, costoEnvio } = get();
        const subtotal = items.reduce((sum, i) => sum + i.subtotal, 0);
        set({ subtotal, total: subtotal + costoEnvio });
      },
    }),
    {
      name: "cart-store",
      partialize: (state) => ({ items: state.items, costoEnvio: state.costoEnvio }),
      onRehydrateStorage: () => () => { useCartStore.getState().recalcular(); },
    }
  )
);
