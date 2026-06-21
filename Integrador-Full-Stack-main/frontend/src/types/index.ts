

export type RolNombre = "ADMIN" | "STOCK" | "PEDIDOS" | "CLIENT";

export interface Usuario {
  id: number;
  nombre: string;
  apellido?: string;
  email: string;
  celular?: string | null;
  roles: RolNombre[];
  creadoEn: string;
  actualizadoEn: string;
  eliminadoEn: string | null;
}

export type LoginResponse = Usuario;

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  nombre: string;
  email: string;
  password: string;
  celular?: string;
}


export interface Categoria {
  id: number;
  nombre: string;
  descripcion?: string | null;
  imagenUrl?: string | null;
  padreId: number | null;
  eliminadoEn: string | null;
}


export interface Direccion {
  id: number;
  usuarioId: number;
  alias?: string | null;
  linea1: string;
  linea2?: string | null;
  ciudad: string;
  provincia?: string | null;
  codigoPostal?: string | null;
  latitud?: number | null;
  longitud?: number | null;
  esPrincipal: boolean;
  creadoEn: string;
}

export interface DireccionFormData {
  alias: string | null;
  linea1: string;
  linea2: string | null;
  ciudad: string;
  provincia: string | null;
  codigoPostal: string | null;
  esPrincipal: boolean;
}


export interface UnidadMedida {
  id: number;
  nombre: string;   
  simbolo: string; 
  tipo: string;     
}

export interface Ingrediente {
  id: number;
  nombre: string;
  descripcion?: string | null;
  esAlergeno: boolean;
  stockDisponible: number;    
  costoUnitario: number;      
  unidadMedidaId: number;    
  creadoEn: string;
  actualizadoEn: string;
  eliminadoEn: string | null;
}


export interface ProductoIngrediente {
  ingredienteId: number;
  cantidad: number;       
  unidadMedidaId: number;   
  esRemovible: boolean;     
}


export interface Producto {
  id: number;
  nombre: string;
  descripcion: string;
  imagenesUrl: string[];
  precioBase: number;       
  precioSugerido: number;     
  tieneAlergenos: boolean;    
  stockCantidad: number;     
  disponible: boolean;
  tipoProducto: "elaborado" | "terminado";
  unidadVentaId: number | null;
  categoriaIds: number[];
  ingredientes: ProductoIngrediente[];
  creadoEn: string;
  actualizadoEn: string;
  eliminadoEn: string | null;
}

export type ProductoFormData = Omit<
  Producto,
  "id" | "creadoEn" | "actualizadoEn" | "eliminadoEn" | "stockCantidad" | "precioSugerido" | "tieneAlergenos"
>;


export interface CostosOperativos {
  salario: number;    
  gas: number;       
  luz: number;       
  alquiler: number;   
  otros: number;      
}

export interface ConfigPrecio {
  porcentajeGanancia: number;      
  unidadesMesEstimadas: number;     
  costos: CostosOperativos;
}


export interface Paginado<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
}


export interface FiltrosProductos {
  busqueda?: string;
  categoriaId?: number;
  precioMin?: number;
  precioMax?: number;
  disponible?: boolean;
  sinAlergenos?: boolean;
  incluirEliminados?: boolean;
  skip?: number;
  limit?: number;
}

export interface FiltrosIngredientes {
  busqueda?: string;
  esAlergeno?: boolean;
  incluirEliminados?: boolean;
  skip?: number;
  limit?: number;
}


export interface ApiError {
  type?: string;
  title: string;
  status: number;
  detail?: string;
  instance?: string;
}


export interface RolPublic {
  codigo: RolNombre;
  nombre: string;
  descripcion?: string | null;
}

export interface AdminUsuarioCreateRequest {
  nombre: string;
  apellido?: string;
  email: string;
  celular?: string;
  password: string;
  roles?: RolNombre[];
}

export interface AdminUsuarioUpdateRequest {
  nombre?: string;
  apellido?: string;
  email?: string;
  celular?: string;
  password?: string;
  roles?: RolNombre[];
}
