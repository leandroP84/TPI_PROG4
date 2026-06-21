import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { direccionesApi } from "../api/direcciones.api";
import type { DireccionFormData } from "../types";

const KEY = "direcciones";

export function useDireccionesQuery() {
  return useQuery({
    queryKey: [KEY],
    queryFn: () => direccionesApi.listar(),
    staleTime: 1000 * 60,
  });
}

export function useDireccionesMutations() {
  const qc = useQueryClient();
  const invalidar = () => qc.invalidateQueries({ queryKey: [KEY] });

  const crear = useMutation({
    mutationFn: (data: DireccionFormData) => direccionesApi.crear(data),
    onSuccess: invalidar,
  });

  const editar = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<DireccionFormData> }) =>
      direccionesApi.editar(id, data),
    onSuccess: invalidar,
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => direccionesApi.eliminar(id),
    onSuccess: invalidar,
  });

  const marcarPrincipal = useMutation({
    mutationFn: (id: number) => direccionesApi.marcarPrincipal(id),
    onSuccess: invalidar,
  });

  return { crear, editar, eliminar, marcarPrincipal };
}
