import { apiClient } from "./client";
import type {
  Usuario, RolPublic, AdminUsuarioCreateRequest, AdminUsuarioUpdateRequest,
} from "../types";

export const usuariosApi = {
  listar(): Promise<Usuario[]> {
    return apiClient.get<Usuario[]>("/auth/admin/usuarios").then((r) => r.data);
  },

  crear(data: AdminUsuarioCreateRequest): Promise<Usuario> {
    return apiClient.post<Usuario>("/auth/admin/usuarios", data).then((r) => r.data);
  },

  actualizar(id: number, data: AdminUsuarioUpdateRequest): Promise<Usuario> {
    return apiClient.patch<Usuario>(`/auth/admin/usuarios/${id}`, data).then((r) => r.data);
  },

  desactivar(id: number): Promise<Usuario> {
    return apiClient.post<Usuario>(`/auth/admin/usuarios/${id}/desactivar`).then((r) => r.data);
  },

  activar(id: number): Promise<Usuario> {
    return apiClient.post<Usuario>(`/auth/admin/usuarios/${id}/activar`).then((r) => r.data);
  },

  roles(): Promise<RolPublic[]> {
    return apiClient.get<RolPublic[]>("/auth/roles").then((r) => r.data);
  },
};
