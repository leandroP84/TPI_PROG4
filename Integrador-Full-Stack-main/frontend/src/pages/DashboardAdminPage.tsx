import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, Legend,
  ResponsiveContainer, CartesianGrid, Cell,
} from "recharts";
import { getDashboardAdmin, getTodosPedidos } from "../api/pedidos.api";
import type { DashboardResumen, PedidoPublic } from "../types/pedidos";
import DateField from "../components/DateField";

const ymKey = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
const inicioMes = (d: Date) => new Date(d.getFullYear(), d.getMonth(), 1);


const ESTADO_LABEL: Record<string, string> = {
  pendiente:  "Pendiente",
  confirmado: "Confirmado",
  en_prep:    "En preparación",
  entregado:  "Entregado",
  cancelado:  "Cancelado",
};

const ESTADO_COLOR: Record<string, string> = {
  confirmado: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
  en_prep:    "bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-400",
  entregado:  "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
  cancelado:  "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
};

const FORMA_PAGO_LABEL: Record<string, string> = {
  MERCADOPAGO:   "Mercado Pago",
  EFECTIVO:      "Efectivo",
  TRANSFERENCIA: "Transferencia",
};

const ESTADO_HEX: Record<string, string> = {
  pendiente:  "#8e8e93",
  confirmado: "#007aff",
  en_prep:    "#af52de",
  entregado:  "#34c759",
  cancelado:  "#ff3b30",
};

const VENTAS = new Set(["confirmado", "en_prep", "entregado"]);

type Granularidad = "dia" | "semana" | "mes";
const GRAN_LABEL: Record<Granularidad, string> = { dia: "Día", semana: "Semana", mes: "Mes" };

const TABLA_LIMITE = 10;

function parseUtc(iso: string): Date {
  return new Date(/Z|[+-]\d{2}:\d{2}$/.test(iso) ? iso : iso + "Z");
}

function fmt(iso: string) {
  return parseUtc(iso).toLocaleString("es-AR", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

function money(val: number | string) {
  return `$${Number(val).toLocaleString("es-AR", { minimumFractionDigits: 2 })}`;
}

function periodoBase(d: Date, g: Granularidad): { key: string; date: Date } {
  let dt: Date;
  if (g === "mes") dt = new Date(d.getFullYear(), d.getMonth(), 1);
  else if (g === "semana") {
    const offset = (d.getDay() + 6) % 7; // lunes = 0
    dt = new Date(d.getFullYear(), d.getMonth(), d.getDate() - offset);
  } else dt = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  return { key, date: dt };
}

export default function DashboardAdminPage() {
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [gran, setGran] = useState<Granularidad>("dia");
  const [tablaOffset, setTablaOffset] = useState(0);
  const [mesVisible, setMesVisible] = useState<Date>(() => inicioMes(new Date()));

  const { data, isLoading, isError } = useQuery<DashboardResumen>({
    queryKey: ["admin-dashboard", desde, hasta],
    queryFn: () => getDashboardAdmin(desde || undefined, hasta || undefined),
  });

  const { data: tabla, isLoading: tablaLoading } = useQuery({
    queryKey: ["dashboard-tabla", tablaOffset, desde, hasta],
    queryFn: () => getTodosPedidos(tablaOffset, TABLA_LIMITE, undefined, desde || undefined, hasta || undefined),
  });
  const pedidosTabla = tabla?.data ?? [];
  const totalTabla = tabla?.total ?? 0;
  const totalPaginas = Math.max(1, Math.ceil(totalTabla / TABLA_LIMITE));
  const paginaActual = Math.floor(tablaOffset / TABLA_LIMITE) + 1;

  const pedidosPorEstado = useMemo(() => {
    const counts: Record<string, number> = {};
    (data?.pedidos ?? []).forEach((p) => {
      counts[p.estadoCodigo] = (counts[p.estadoCodigo] ?? 0) + 1;
    });
    return Object.entries(counts).map(([estadoCodigo, cantidad]) => ({
      estadoCodigo,
      estado: ESTADO_LABEL[estadoCodigo] ?? estadoCodigo,
      cantidad,
    }));
  }, [data]);

  const navMes = gran === "dia" || gran === "semana";

  const ventasPorPeriodo = useMemo(() => {
    const acc = new Map<string, { label: string; ingresos: number; cantidad: number }>();
    const ventas = (data?.pedidos ?? []).filter((p) => VENTAS.has(p.estadoCodigo));
    const enRango = navMes
      ? ventas.filter((p) => {
          const d = parseUtc(p.creadoEn);
          return d.getFullYear() === mesVisible.getFullYear() && d.getMonth() === mesVisible.getMonth();
        })
      : ventas;

    enRango.forEach((p) => {
      const d = parseUtc(p.creadoEn);
      const { key, date } = periodoBase(d, gran);
      const label =
        gran === "mes"
          ? date.toLocaleDateString("es-AR", { month: "short", year: "numeric" })
          : gran === "semana"
            ? date.toLocaleDateString("es-AR", { day: "2-digit", month: "short" })
            : String(date.getDate());   // día: número del día del mes
      const cur = acc.get(key) ?? { label, ingresos: 0, cantidad: 0 };
      cur.ingresos += Number(p.total);
      cur.cantidad += 1;
      acc.set(key, cur);
    });
    return [...acc.entries()]
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([, v]) => ({ periodo: v.label, ingresos: v.ingresos, cantidad: v.cantidad }));
  }, [data, gran, navMes, mesVisible]);

  const mesMinKey = useMemo<string | null>(() => {
    const keys = (data?.pedidos ?? []).map((p) => ymKey(parseUtc(p.creadoEn)));
    return keys.length ? keys.reduce((a, b) => (a < b ? a : b)) : null;
  }, [data]);
  const puedeAvanzar = ymKey(mesVisible) < ymKey(new Date());
  const puedeRetroceder = mesMinKey !== null && ymKey(mesVisible) > mesMinKey;
  const irMes = (delta: number) =>
    setMesVisible((m) => new Date(m.getFullYear(), m.getMonth() + delta, 1));
  const labelMesVisible = (() => {
    const n = mesVisible.toLocaleDateString("es-AR", { month: "long" });
    return n.charAt(0).toUpperCase() + n.slice(1) + " " + mesVisible.getFullYear();
  })();

  const topProductos = data?.topProductos ?? [];

  const limpiarFiltro = () => { setDesde(""); setHasta(""); setTablaOffset(0); };
  const hayFiltro = desde !== "" || hasta !== "";

  return (
    <div className="max-w-5xl mx-auto p-4 md:p-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Panel de Administrador</h1>
          <p className="text-gray-500 dark:text-gray-400">Métricas del negocio: ventas, pedidos y productos.</p>
        </div>

        <div className="flex items-end gap-2">
          <div className="flex flex-col text-xs font-semibold text-gray-500 dark:text-gray-400">
            Desde
            <DateField value={desde} max={hasta || undefined} placeholder="Desde"
              onChange={(v) => { setDesde(v); setTablaOffset(0); }} />
          </div>
          <div className="flex flex-col text-xs font-semibold text-gray-500 dark:text-gray-400">
            Hasta
            <DateField value={hasta} min={desde || undefined} placeholder="Hasta"
              onChange={(v) => { setHasta(v); setTablaOffset(0); }} />
          </div>
          {hayFiltro && (
            <button type="button" onClick={limpiarFiltro}
              className="px-3 py-1.5 text-sm rounded-lg bg-gray-100 dark:bg-[#2c2c2e] text-gray-700 dark:text-gray-200 hover:opacity-80 transition-opacity">
              Limpiar
            </button>
          )}
        </div>
      </header>

      {isLoading && (
        <p className="text-center text-gray-500 dark:text-gray-400 py-12">Cargando resumen…</p>
      )}
      {isError && (
        <p className="text-center text-[#ff3b30] dark:text-[#ff453a] py-12">Error al cargar el resumen.</p>
      )}

      {data && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
            <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl p-5 shadow-sm">
              <p className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                Pedidos generados
              </p>
              <p className="mt-2 text-4xl font-bold text-gray-900 dark:text-white">
                {data.totalPedidos}
              </p>
            </div>
            <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl p-5 shadow-sm">
              <p className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                Ingresos por ventas
              </p>
              <p className="mt-2 text-4xl font-bold text-[#34c759] dark:text-[#30d158]">
                {money(data.ingresosTotal)}
              </p>
            </div>
            <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl p-5 shadow-sm">
              <p className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                Usuarios registrados
              </p>
              <p className="mt-2 text-4xl font-bold text-[#007aff] dark:text-[#0a84ff]">
                {data.usuariosRegistrados}
              </p>
            </div>
          </div>

          {data.pedidos.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-8">
              <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl p-5 shadow-sm">
                <h2 className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-4">
                  Pedidos por estado
                </h2>
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={pedidosPorEstado}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#8e8e9333" />
                    <XAxis dataKey="estado" tick={{ fill: "#9ca3af", fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                    <YAxis allowDecimals={false} tick={{ fill: "#9ca3af", fontSize: 12 }} />
                    <Tooltip
                      cursor={{ fill: "#8e8e9322" }}
                      contentStyle={{ background: "#1c1c1e", border: "1px solid #3a3a3c", borderRadius: 8, color: "#fff" }}
                    />
                    <Bar dataKey="cantidad" radius={[6, 6, 0, 0]}>
                      {pedidosPorEstado.map((d) => (
                        <Cell key={d.estadoCodigo} fill={ESTADO_HEX[d.estadoCodigo] ?? "#007aff"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl p-5 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                    Ventas por período
                  </h2>
                  <div className="flex rounded-lg overflow-hidden border border-gray-200 dark:border-[#3a3a3c]">
                    {(["dia", "semana", "mes"] as Granularidad[]).map((g) => (
                      <button key={g} type="button" onClick={() => setGran(g)}
                        className={`px-2.5 py-1 text-xs font-medium transition-colors ${
                          gran === g
                            ? "bg-[#007aff] dark:bg-[#0a84ff] text-white"
                            : "bg-white dark:bg-[#1c1c1e] text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-[#2c2c2e]"
                        }`}>
                        {GRAN_LABEL[g]}
                      </button>
                    ))}
                  </div>
                </div>

                {navMes && (
                  <div className="flex items-center justify-center gap-4 mb-3">
                    <button type="button" onClick={() => irMes(-1)} disabled={!puedeRetroceder}
                      aria-label="Mes anterior"
                      className="w-8 h-8 rounded-lg flex items-center justify-center text-lg text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-[#2c2c2e] disabled:opacity-30 disabled:cursor-not-allowed">‹</button>
                    <span className="text-sm font-semibold text-gray-900 dark:text-white min-w-[130px] text-center">
                      {labelMesVisible}
                    </span>
                    <button type="button" onClick={() => irMes(1)} disabled={!puedeAvanzar}
                      aria-label="Mes siguiente"
                      className="w-8 h-8 rounded-lg flex items-center justify-center text-lg text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-[#2c2c2e] disabled:opacity-30 disabled:cursor-not-allowed">›</button>
                  </div>
                )}

                {ventasPorPeriodo.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={ventasPorPeriodo}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#8e8e9333" />
                      <XAxis dataKey="periodo" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <YAxis yAxisId="monto" tick={{ fill: "#9ca3af", fontSize: 11 }} width={66}
                        tickFormatter={(v) => `$${Number(v).toLocaleString("es-AR")}`} />
                      <YAxis yAxisId="cant" orientation="right" allowDecimals={false}
                        tick={{ fill: "#9ca3af", fontSize: 11 }} width={32} />
                      <Tooltip
                        cursor={{ fill: "#8e8e9322" }}
                        formatter={(v, name) => (name === "Ingresos" ? money(Number(v)) : v)}
                        contentStyle={{ background: "#1c1c1e", border: "1px solid #3a3a3c", borderRadius: 8, color: "#fff" }}
                      />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Line yAxisId="monto" type="monotone" dataKey="ingresos" name="Ingresos" stroke="#34c759" strokeWidth={2} dot={{ r: 3 }} />
                      <Line yAxisId="cant" type="monotone" dataKey="cantidad" name="Pedidos" stroke="#007aff" strokeWidth={2} dot={{ r: 3 }} />
                    </LineChart>
                  </ResponsiveContainer>
                ) : (
                  <p className="text-center text-gray-400 dark:text-gray-500 py-16 text-sm">
                    Sin ventas en el período seleccionado.
                  </p>
                )}
              </div>
            </div>
          )}

          <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl shadow-sm mb-8 p-5">
            <h2 className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-1">
              Productos más vendidos
            </h2>
            <p className="text-xs text-gray-400 dark:text-gray-500 mb-4">Sobre pedidos entregados.</p>
            {topProductos.length === 0 ? (
              <p className="text-center text-gray-400 dark:text-gray-500 py-10 text-sm">
                Todavía no hay productos entregados en el período.
              </p>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <ResponsiveContainer width="100%" height={Math.max(180, topProductos.length * 36)}>
                  <BarChart data={topProductos} layout="vertical" margin={{ left: 8, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#8e8e9333" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fill: "#9ca3af", fontSize: 11 }} />
                    <YAxis type="category" dataKey="nombre" width={130} tick={{ fill: "#9ca3af", fontSize: 11 }} />
                    <Tooltip
                      cursor={{ fill: "#8e8e9322" }}
                      contentStyle={{ background: "#1c1c1e", border: "1px solid #3a3a3c", borderRadius: 8, color: "#fff" }}
                    />
                    <Bar dataKey="cantidadVendida" name="Cantidad" fill="#ff9500" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>

                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-gray-200 dark:border-[#3a3a3c] text-gray-500 dark:text-gray-400">
                        <th className="text-left font-medium px-3 py-2">Producto</th>
                        <th className="text-right font-medium px-3 py-2">Vendidos</th>
                        <th className="text-right font-medium px-3 py-2">Ingreso</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-[#2c2c2e]">
                      {topProductos.map((p) => (
                        <tr key={p.productoId}>
                          <td className="px-3 py-2 text-gray-900 dark:text-white">{p.nombre}</td>
                          <td className="px-3 py-2 text-right text-gray-600 dark:text-gray-300">{p.cantidadVendida}</td>
                          <td className="px-3 py-2 text-right font-semibold text-[#34c759] dark:text-[#30d158] whitespace-nowrap">{money(p.ingresoTotal)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          <div className="bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-2xl shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-gray-100 dark:border-[#3a3a3c] flex items-center justify-between gap-3 flex-wrap">
              <h2 className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                Detalle de pedidos
              </h2>
              <span className="text-xs text-gray-400 dark:text-gray-500">{totalTabla} en total</span>
            </div>

            {tablaLoading ? (
              <p className="text-center text-gray-500 dark:text-gray-400 py-12">Cargando pedidos…</p>
            ) : pedidosTabla.length === 0 ? (
              <p className="text-center text-gray-500 dark:text-gray-400 py-12">
                No hay pedidos en el período.
              </p>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-gray-200 dark:border-[#3a3a3c] text-gray-500 dark:text-gray-400">
                        <th className="text-left font-medium px-5 py-3">Pedido</th>
                        <th className="text-left font-medium px-5 py-3">Fecha</th>
                        <th className="text-left font-medium px-5 py-3">Cliente</th>
                        <th className="text-left font-medium px-5 py-3">Pago</th>
                        <th className="text-left font-medium px-5 py-3">Estado</th>
                        <th className="text-right font-medium px-5 py-3">Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-[#2c2c2e]">
                      {pedidosTabla.map((p: PedidoPublic) => (
                        <tr key={p.id} className="hover:bg-gray-50 dark:hover:bg-[#2c2c2e] transition-colors">
                          <td className="px-5 py-3 font-medium text-gray-900 dark:text-white">#{p.id}</td>
                          <td className="px-5 py-3 text-gray-600 dark:text-gray-400 whitespace-nowrap">{fmt(p.creadoEn)}</td>
                          <td className="px-5 py-3 text-gray-600 dark:text-gray-400">#{p.usuarioId}</td>
                          <td className="px-5 py-3 text-gray-600 dark:text-gray-400">
                            {FORMA_PAGO_LABEL[p.formaPagoCodigo] ?? p.formaPagoCodigo}
                          </td>
                          <td className="px-5 py-3">
                            <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-semibold ${ESTADO_COLOR[p.estadoCodigo] ?? "bg-gray-100 text-gray-700"}`}>
                              {ESTADO_LABEL[p.estadoCodigo] ?? p.estadoCodigo}
                            </span>
                          </td>
                          <td className="px-5 py-3 text-right font-semibold text-gray-900 dark:text-white whitespace-nowrap">
                            {money(p.total)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="flex items-center justify-center gap-3 py-4 border-t border-gray-100 dark:border-[#3a3a3c]">
                  <button
                    type="button"
                    onClick={() => setTablaOffset(Math.max(0, tablaOffset - TABLA_LIMITE))}
                    disabled={tablaOffset === 0}
                    className="px-4 py-2 rounded-lg bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] text-sm font-medium disabled:opacity-40 hover:bg-gray-50 dark:hover:bg-[#2c2c2e] transition-colors"
                  >
                    Anterior
                  </button>
                  <span className="text-sm text-gray-600 dark:text-gray-400">
                    Página {paginaActual} de {totalPaginas}
                  </span>
                  <button
                    type="button"
                    onClick={() => setTablaOffset(tablaOffset + TABLA_LIMITE)}
                    disabled={paginaActual >= totalPaginas}
                    className="px-4 py-2 rounded-lg bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] text-sm font-medium disabled:opacity-40 hover:bg-gray-50 dark:hover:bg-[#2c2c2e] transition-colors"
                  >
                    Siguiente
                  </button>
                </div>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}
