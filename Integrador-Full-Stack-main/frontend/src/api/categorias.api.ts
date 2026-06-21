import { apiClient } from "./client";
import type { Categoria } from "../types";

function mapCategoria(c: any): Categoria {
  const { parentId, ...rest } = c;
  return { ...rest, padreId: parentId ?? null };
}

export interface CategoriaFormData {
  nombre: string;
  descripcion: string | null;
  imagenUrl: string | null;
  padreId: number | null;
}

export const categoriasApi = {
  listar(incluirEliminados = false): Promise<Categoria[]> {
    return apiClient
      .get<any[]>("/categorias", {
        params: incluirEliminados ? { include_deleted: true } : {},
      })
      .then(r => r.data.map(mapCategoria));
  },

  crear(data: CategoriaFormData): Promise<Categoria> {

    return apiClient.post<any>("/categorias", {
      nombre: data.nombre,
      descripcion: data.descripcion,
      imagenUrl: data.imagenUrl,
      parentId: data.padreId,
    }).then(r => mapCategoria(r.data));
  },

  editar(id: number, data: Partial<CategoriaFormData>): Promise<Categoria> {
    const body: Record<string, unknown> = {};
    if (data.nombre !== undefined)      body.nombre     = data.nombre;
    if (data.descripcion !== undefined) body.descripcion = data.descripcion;
    if (data.imagenUrl !== undefined)   body.imagenUrl  = data.imagenUrl;
    if (data.padreId !== undefined)     body.parentId   = data.padreId;
    return apiClient.patch<any>(`/categorias/${id}`, body).then(r => mapCategoria(r.data));
  },

  eliminar(id: number): Promise<void> {
    return apiClient.delete(`/categorias/${id}`).then(() => undefined);
  },

  reactivar(id: number): Promise<Categoria> {
    return apiClient.post<any>(`/categorias/${id}/reactivar`).then(r => mapCategoria(r.data));
  },
};
