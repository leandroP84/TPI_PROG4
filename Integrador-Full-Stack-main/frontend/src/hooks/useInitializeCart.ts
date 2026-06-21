import { useEffect } from "react";
import { useAuthStore } from "../stores/authStore";
import { useCartStore } from "../stores/cartStore";
import { getCarritoActual } from "../api/pedidos.api";

export function useInitializeCart() {
  const user = useAuthStore((s) => s.user);
  const setCarrito = useCartStore((s) => s.setCarrito);
  const setIsLoading = useCartStore((s) => s.setIsLoading);

  useEffect(() => {
    const initCart = async () => {
      if (!user?.roles.includes("CLIENT")) {
        return;
      }

      try {
        setIsLoading(true);
        const carrito = await getCarritoActual();
        setCarrito(carrito);
      } catch (error) {
        console.error("Error al cargar carrito:", error);
      } finally {
        setIsLoading(false);
      }
    };

    initCart();
  }, [user, setCarrito, setIsLoading]);
}
