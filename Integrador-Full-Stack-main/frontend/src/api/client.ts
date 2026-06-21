import axios from "axios";
import { useAuthStore } from "../stores/authStore";

function camelToSnake(s: string): string {
  return s.replace(/[A-Z]/g, c => "_" + c.toLowerCase());
}

function snakeToCamel(s: string): string {
  return s.replace(/_([a-z])/g, (_, c) => c.toUpperCase());
}

function transformKeys(obj: unknown, fn: (k: string) => string): unknown {
  if (Array.isArray(obj)) return obj.map(v => transformKeys(v, fn));
  if (obj !== null && typeof obj === "object") {
    return Object.fromEntries(
      Object.entries(obj as Record<string, unknown>).map(([k, v]) => [fn(k), transformKeys(v, fn)])
    );
  }
  return obj;
}

function renameKeys(obj: unknown, map: Record<string, string>): unknown {
  if (Array.isArray(obj)) return obj.map(v => renameKeys(v, map));
  if (obj !== null && typeof obj === "object") {
    return Object.fromEntries(
      Object.entries(obj as Record<string, unknown>).map(([k, v]) => [
        map[k] ?? k,
        renameKeys(v, map),
      ])
    );
  }
  return obj;
}

const RESPONSE_RENAMES: Record<string, string> = {
  createdAt: "creadoEn",
  updatedAt: "actualizadoEn",
  deletedAt: "eliminadoEn",
};

const _RAW_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const BASE_URL = _RAW_URL.endsWith("/api/v1") ? _RAW_URL : _RAW_URL.replace(/\/$/, "") + "/api/v1";

export const apiClient = axios.create({
  baseURL: BASE_URL,
  withCredentials: true, 
});

apiClient.interceptors.request.use((config) => {
  if (config.data && !(config.data instanceof FormData)) {
    config.data = transformKeys(config.data, camelToSnake);
  }
  if (config.params) config.params = transformKeys(config.params, camelToSnake);
  return config;
});

let isRefreshing = false;
let refreshQueue: Array<(ok: boolean) => void> = [];

function flushQueue(ok: boolean) {
  refreshQueue.forEach((cb) => cb(ok));
  refreshQueue = [];
}

apiClient.interceptors.response.use(
  (res) => {
    const camel = transformKeys(res.data, snakeToCamel);
    res.data = renameKeys(camel, RESPONSE_RENAMES);
    return res;
  },
  async (error) => {
    const original = error.config;

    const isRefreshEndpoint = original?.url?.includes("/auth/refresh");

    if (error.response?.status === 401 && !original?._retry && !isRefreshEndpoint) {
      original._retry = true;

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          refreshQueue.push((ok) => {
            if (ok) resolve(apiClient(original));
            else reject(error.response?.data ?? error);
          });
        });
      }

      isRefreshing = true;

      try {
        await apiClient.post("/auth/refresh");
        flushQueue(true);
        return apiClient(original);
      } catch {
        flushQueue(false);
        useAuthStore.getState().logout();
        return Promise.reject(error.response?.data ?? error);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error.response?.data ?? error);
  }
);
