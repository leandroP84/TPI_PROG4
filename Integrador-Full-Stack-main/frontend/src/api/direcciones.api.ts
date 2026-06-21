import { apiClient } from "./client";
import type { Direccion, DireccionFormData } from "../types";

export const direccionesApi = {
  listar(): Promise<Direccion[]> {
    return apiClient
      .get<{ data: Direccion[]; total: number }>("/direcciones")
      .then((r) => r.data.data);
  },

  crear(data: DireccionFormData): Promise<Direccion> {
    return apiClient.post<Direccion>("/direcciones", data).then((r) => r.data);
  },

  editar(id: number, data: Partial<DireccionFormData>): Promise<Direccion> {
    return apiClient.patch<Direccion>(`/direcciones/${id}`, data).then((r) => r.data);
  },

  eliminar(id: number): Promise<void> {
    return apiClient.delete(`/direcciones/${id}`).then(() => undefined);
  },

  marcarPrincipal(id: number): Promise<Direccion> {
    return apiClient
      .patch<Direccion>(`/direcciones/${id}`, { esPrincipal: true })
      .then((r) => r.data);
  },
};
