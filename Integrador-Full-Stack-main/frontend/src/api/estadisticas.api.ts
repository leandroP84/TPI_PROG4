import { apiClient } from "./client";

export interface ResumenKPI {
  ventasHoy: number;
  ticketPromedio: number;
  pedidosActivos: number;
  ingresosMesActual: number;
}

export interface VentasPeriodoItem {
  periodo: string;
  totalVentas: number;
  cantidadPedidos: number;
}

export interface ProductoTopItem {
  productoId: number;
  nombre: string;
  cantidadVendida: number;
  ingresos: number;
}

export interface PedidosEstadoItem {
  estadoCodigo: string;
  cantidad: number;
}

export interface IngresosFormaPagoItem {
  formaPagoCodigo: string;
  total: number;
  cantidad: number;
}

export async function getResumen(): Promise<ResumenKPI> {
  const { data } = await apiClient.get<ResumenKPI>("/estadisticas/resumen");
  return data;
}

export async function getVentasPeriodo(
  desde: string,
  hasta: string,
  agrupacion: "day" | "week" | "month" = "day",
): Promise<VentasPeriodoItem[]> {
  const { data } = await apiClient.get<VentasPeriodoItem[]>("/estadisticas/ventas", {
    params: { desde, hasta, agrupacion },
  });
  return data;
}

export async function getProductosTop(limit = 10): Promise<ProductoTopItem[]> {
  const { data } = await apiClient.get<ProductoTopItem[]>("/estadisticas/productos-top", {
    params: { limit },
  });
  return data;
}

export async function getPedidosPorEstado(): Promise<PedidosEstadoItem[]> {
  const { data } = await apiClient.get<PedidosEstadoItem[]>("/estadisticas/pedidos-por-estado");
  return data;
}

export async function getIngresosPorFormaPago(
  desde: string,
  hasta: string,
): Promise<IngresosFormaPagoItem[]> {
  const { data } = await apiClient.get<IngresosFormaPagoItem[]>("/estadisticas/ingresos", {
    params: { desde, hasta },
  });
  return data;
}
