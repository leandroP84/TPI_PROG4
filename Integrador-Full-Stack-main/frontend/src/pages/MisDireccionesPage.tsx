import { useState } from "react";
import { useDireccionesQuery, useDireccionesMutations } from "../hooks/useDirecciones";
import type { Direccion, DireccionFormData } from "../types";

type ModalState =
  | { tipo: "cerrado" }
  | { tipo: "nueva" }
  | { tipo: "editar"; direccion: Direccion };

const FORM_VACIO: DireccionFormData = {
  alias: "",
  linea1: "",
  linea2: "",
  ciudad: "",
  provincia: "",
  codigoPostal: "",
  esPrincipal: false,
};

export default function MisDireccionesPage() {
  const { data: direcciones = [], isLoading, isError } = useDireccionesQuery();
  const { crear, editar, eliminar, marcarPrincipal } = useDireccionesMutations();

  const [modal, setModal] = useState<ModalState>({ tipo: "cerrado" });
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  function abrirNueva() {
    setErrorMsg(null);
    setModal({ tipo: "nueva" });
  }

  function abrirEditar(direccion: Direccion) {
    setErrorMsg(null);
    setModal({ tipo: "editar", direccion });
  }

  function cerrarModal() {
    setModal({ tipo: "cerrado" });
  }

  function handleGuardar(data: DireccionFormData) {
    setErrorMsg(null);
    if (modal.tipo === "editar") {
      editar.mutate(
        { id: modal.direccion.id, data },
        { onSuccess: cerrarModal, onError: (e) => setErrorMsg(extractError(e)) },
      );
    } else {
      crear.mutate(data, {
        onSuccess: cerrarModal,
        onError: (e) => setErrorMsg(extractError(e)),
      });
    }
  }

  function handleEliminar(d: Direccion) {
    if (!confirm(`¿Eliminar la dirección "${d.alias || d.linea1}"?`)) return;
    setErrorMsg(null);
    eliminar.mutate(d.id, { onError: (e) => setErrorMsg(extractError(e)) });
  }

  function handlePrincipal(d: Direccion) {
    setErrorMsg(null);
    marcarPrincipal.mutate(d.id, { onError: (e) => setErrorMsg(extractError(e)) });
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-[#000000] py-8">
      <div className="max-w-3xl mx-auto px-4">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Mis Direcciones</h1>
          <button
            onClick={abrirNueva}
            className="bg-[#007aff] dark:bg-[#0a84ff] text-white font-semibold px-4 py-2 rounded-lg hover:opacity-90 transition-opacity"
          >
            + Nueva dirección
          </button>
        </div>

        {errorMsg && (
          <div className="mb-4 bg-red-50 dark:bg-[#5c2c2c] border border-red-200 dark:border-[#ff453a] rounded-lg p-3 text-red-700 dark:text-[#ff453a]">
            {errorMsg}
          </div>
        )}

        {isLoading && <p className="text-gray-500 dark:text-gray-400">Cargando…</p>}
        {isError && <p className="text-red-600 dark:text-[#ff453a]">No se pudieron cargar las direcciones.</p>}

        {!isLoading && !isError && direcciones.length === 0 && (
          <div className="bg-white dark:bg-[#1c1c1e] rounded-lg shadow p-8 text-center">
            <p className="text-gray-600 dark:text-gray-400 mb-4">Todavía no tenés direcciones cargadas.</p>
            <button
              onClick={abrirNueva}
              className="bg-[#007aff] dark:bg-[#0a84ff] text-white font-semibold px-4 py-2 rounded-lg hover:opacity-90"
            >
              Agregar mi primera dirección
            </button>
          </div>
        )}

        <div className="space-y-3">
          {direcciones.map((d) => (
            <div
              key={d.id}
              className="bg-white dark:bg-[#1c1c1e] rounded-lg shadow p-4 flex items-start justify-between gap-4"
            >
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-semibold text-gray-900 dark:text-white">
                    {d.alias || "Sin alias"}
                  </span>
                  {d.esPrincipal && (
                    <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-[#34c759]/15 text-[#1f8f3b] dark:text-[#30d158]">
                      Principal
                    </span>
                  )}
                </div>
                <p className="text-sm text-gray-700 dark:text-gray-300">
                  {d.linea1}{d.linea2 ? `, ${d.linea2}` : ""}
                </p>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  {d.ciudad}{d.provincia ? `, ${d.provincia}` : ""}{d.codigoPostal ? ` (${d.codigoPostal})` : ""}
                </p>
              </div>
              <div className="flex flex-col items-end gap-2 shrink-0">
                {!d.esPrincipal && (
                  <button
                    onClick={() => handlePrincipal(d)}
                    className="text-sm text-[#007aff] dark:text-[#0a84ff] hover:underline"
                  >
                    Hacer principal
                  </button>
                )}
                <div className="flex gap-2">
                  <button
                    onClick={() => abrirEditar(d)}
                    className="text-sm px-3 py-1 rounded-md bg-gray-100 dark:bg-[#2c2c2e] text-gray-800 dark:text-white hover:bg-gray-200 dark:hover:bg-[#3a3a3c]"
                  >
                    Editar
                  </button>
                  <button
                    onClick={() => handleEliminar(d)}
                    className="text-sm px-3 py-1 rounded-md bg-red-50 dark:bg-[#5c2c2c] text-red-700 dark:text-[#ff453a] hover:opacity-90"
                  >
                    Eliminar
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {modal.tipo !== "cerrado" && (
        <DireccionFormModal
          inicial={modal.tipo === "editar" ? toFormData(modal.direccion) : FORM_VACIO}
          titulo={modal.tipo === "editar" ? "Editar dirección" : "Nueva dirección"}
          guardando={crear.isPending || editar.isPending}
          onGuardar={handleGuardar}
          onCancelar={cerrarModal}
        />
      )}
    </div>
  );
}

function DireccionFormModal({
  inicial,
  titulo,
  guardando,
  onGuardar,
  onCancelar,
}: {
  inicial: DireccionFormData;
  titulo: string;
  guardando: boolean;
  onGuardar: (data: DireccionFormData) => void;
  onCancelar: () => void;
}) {
  const [form, setForm] = useState<DireccionFormData>(inicial);

  function set<K extends keyof DireccionFormData>(key: K, value: DireccionFormData[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    onGuardar({
      ...form,
      alias: form.alias?.trim() || null,
      linea2: form.linea2?.trim() || null,
      provincia: form.provincia?.trim() || null,
      codigoPostal: form.codigoPostal?.trim() || null,
    });
  }

  const input =
    "w-full px-3 py-2 border border-gray-300 dark:border-[#3a3a3c] rounded-lg bg-white dark:bg-[#2c2c2e] text-gray-900 dark:text-white focus:outline-none focus:border-[#007aff]";

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <form
        onSubmit={submit}
        className="bg-white dark:bg-[#1c1c1e] rounded-lg shadow-xl w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto"
      >
        <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">{titulo}</h2>

        <div className="space-y-3">
          <div>
            <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Alias (ej: Casa, Trabajo)</label>
            <input className={input} value={form.alias ?? ""} onChange={(e) => set("alias", e.target.value)} />
          </div>
          <div>
            <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Dirección *</label>
            <input className={input} required value={form.linea1} onChange={(e) => set("linea1", e.target.value)} placeholder="Calle y número" />
          </div>
          <div>
            <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Piso / Depto / Referencia</label>
            <input className={input} value={form.linea2 ?? ""} onChange={(e) => set("linea2", e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Ciudad *</label>
              <input className={input} required value={form.ciudad} onChange={(e) => set("ciudad", e.target.value)} />
            </div>
            <div>
              <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Provincia</label>
              <input className={input} value={form.provincia ?? ""} onChange={(e) => set("provincia", e.target.value)} />
            </div>
          </div>
          <div>
            <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">Código postal</label>
            <input className={input} value={form.codigoPostal ?? ""} onChange={(e) => set("codigoPostal", e.target.value)} />
          </div>
          <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
            <input
              type="checkbox"
              checked={form.esPrincipal}
              onChange={(e) => set("esPrincipal", e.target.checked)}
            />
            Marcar como dirección principal
          </label>
        </div>

        <div className="flex gap-3 mt-6">
          <button
            type="submit"
            disabled={guardando}
            className="flex-1 bg-[#007aff] dark:bg-[#0a84ff] text-white font-semibold py-2 rounded-lg hover:opacity-90 disabled:opacity-50"
          >
            {guardando ? "Guardando…" : "Guardar"}
          </button>
          <button
            type="button"
            onClick={onCancelar}
            className="flex-1 bg-gray-100 dark:bg-[#2c2c2e] text-gray-900 dark:text-white font-semibold py-2 rounded-lg hover:bg-gray-200 dark:hover:bg-[#3a3a3c]"
          >
            Cancelar
          </button>
        </div>
      </form>
    </div>
  );
}


function toFormData(d: Direccion): DireccionFormData {
  return {
    alias: d.alias ?? "",
    linea1: d.linea1,
    linea2: d.linea2 ?? "",
    ciudad: d.ciudad,
    provincia: d.provincia ?? "",
    codigoPostal: d.codigoPostal ?? "",
    esPrincipal: d.esPrincipal,
  };
}

function extractError(e: unknown): string {
  if (typeof e === "object" && e !== null) {
    const detail = (e as Record<string, unknown>).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d: unknown) => (d as Record<string, string>).msg).join(", ");
  }
  return "Ocurrió un error inesperado.";
}
