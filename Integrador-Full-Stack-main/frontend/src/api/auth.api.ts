import { apiClient } from "./client";
import { useAuthStore } from "../stores/authStore";
import type { LoginRequest, RegisterRequest, Usuario } from "../types";

export const authApi = {
  login(data: LoginRequest): Promise<Usuario> {
    return apiClient.post<Usuario>("/auth/login", data).then((r) => {
      useAuthStore.getState().login(r.data);
      return r.data;
    });
  },

  registro(data: RegisterRequest): Promise<Usuario> {
    return apiClient.post<Usuario>("/auth/registro", data).then((r) => {
      useAuthStore.getState().login(r.data);
      return r.data;
    });
  },

  logout(): Promise<void> {
    return apiClient
      .post("/auth/logout")
      .then(() => undefined)
      .catch(() => undefined)
      .finally(() => useAuthStore.getState().logout());
  },
};
