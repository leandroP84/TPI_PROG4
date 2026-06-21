
export type EstadoPedidoCodigo =
  | "pendiente"
  | "confirmado"
  | "en_prep"
  | "entregado"
  | "cancelado";

export type FormaPagoCodigo =
  | "MERCADOPAGO"
  | "EFECTIVO"
  | "TRANSFERENCIA";

export interface EstadoPedido {
  codigo: EstadoPedidoCodigo;
  descripcion: string;
  orden: number;
  esTerminal: boolean;
}

export interface FormaPago {
  codigo: FormaPagoCodigo;
  descripcion: string;
  habilitado: boolean;
}

export interface DetallePedidoPublic {
  productoId: number;
  cantidad: number;
  nombreSnapshot: string;
  precioSnapshot: number;
  subtotalSnap: number;
  personalizacion?: number[] | null;
}

export interface HistorialEstadoPublic {
  id: number;
  estadoDesde?: string | null;
  estadoHacia: EstadoPedidoCodigo;
  usuarioId?: number | null;
  usuarioNombre?: string | null;
  motivo?: string | null;
  creadoEn: string;
}

export interface PedidoConDetalle {
  id: number;
  usuarioId: number;
  direccionId?: number | null;
  estadoCodigo: EstadoPedidoCodigo;
  formaPagoCodigo: FormaPagoCodigo;
  subtotal: number;
  descuento: number;
  costoEnvio: number;
  total: number;
  notas?: string | null;
  creadoEn: string;
  items: DetallePedidoPublic[];
  historial: HistorialEstadoPublic[];
}

export interface PedidoPublic {
  id: number;
  usuarioId: number;
  direccionId?: number | null;
  estadoCodigo: EstadoPedidoCodigo;
  formaPagoCodigo: FormaPagoCodigo;
  subtotal: number;
  descuento: number;
  costoEnvio: number;
  total: number;
  notas?: string | null;
  creadoEn: string;
}

export interface PedidoList {
  data: PedidoPublic[];
  total: number;
}

export interface ItemPedidoRequest {
  productoId: number;
  cantidad: number;
  personalizacion?: number[] | null;
}

export interface ConfirmarCompraRequest {
  formaPagoCodigo: FormaPagoCodigo;
  direccionId?: number | null;
  notas?: string | null;
}

export interface AvanzarEstadoRequest {
  estadoHacia: EstadoPedidoCodigo;
  motivo?: string | null;
}

export interface DashboardPedidoItem {
  id: number;
  usuarioId: number;
  estadoCodigo: EstadoPedidoCodigo;
  formaPagoCodigo: FormaPagoCodigo;
  total: number;
  creadoEn: string;
}

export interface TopProductoItem {
  productoId: number;
  nombre: string;
  cantidadVendida: number;
  ingresoTotal: number;
}

export interface DashboardResumen {
  totalPedidos: number;
  ingresosTotal: number;
  usuariosRegistrados: number;
  pedidos: DashboardPedidoItem[];
  topProductos: TopProductoItem[];
}

export interface Pago {
  id: number;
  pedidoId: number;
  mpPaymentId?: number | null;
  mpStatus: string;
  mpStatusDetail?: string | null;
  externalReference: string;
  idempotencyKey: string;
  transactionAmount: number;
  paymentMethodId?: string | null;
  creadoEn: string;
  actualizadoEn: string;
}
