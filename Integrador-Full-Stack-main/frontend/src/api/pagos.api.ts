import { apiClient } from "./client";


export async function crearPreferencia(direccionId?: number | null): Promise<string> {
  const { data } = await apiClient.post<{ initPoint: string }>(
    "/pagos/preferencia",
    direccionId != null ? { direccionId } : {},
  );
  return data.initPoint;
}

export interface ConfirmarPagoResultado {
  pedidoId: number;
  estadoCodigo: string | null;
  mpStatus: string;
  confirmado: boolean;
}

export async function confirmarPago(paymentId: string | null): Promise<ConfirmarPagoResultado> {
  const { data } = await apiClient.post<ConfirmarPagoResultado>("/pagos/confirmar", { paymentId });
  return data;
}


export async function verificarPagoPedido(pedidoId: number): Promise<ConfirmarPagoResultado> {
  const { data } = await apiClient.post<ConfirmarPagoResultado>("/pagos/verificar", { pedidoId });
  return data;
}
