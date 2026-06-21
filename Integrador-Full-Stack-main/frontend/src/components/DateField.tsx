import { useEffect, useMemo, useRef, useState } from "react";

const MESES = [
  "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
  "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
];
const DIAS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"];

const pad = (n: number) => String(n).padStart(2, "0");
const toKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

function parseKey(s?: string): Date | null {
  if (!s) return null;
  const [y, m, d] = s.split("-").map(Number);
  if (!y || !m || !d) return null;
  return new Date(y, m - 1, d);
}

interface Props {
  value: string;                 
  onChange: (v: string) => void;
  placeholder?: string;
  min?: string;
  max?: string;
}

export default function DateField({ value, onChange, placeholder = "Elegir fecha", min, max }: Props) {
  const [open, setOpen] = useState(false);
  const selected = useMemo(() => parseKey(value), [value]);
  const [view, setView] = useState<Date>(() => selected ?? new Date());
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => { if (selected) setView(selected); }, [value]); 
  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  const year = view.getFullYear();
  const month = view.getMonth();
  const firstWeekday = (new Date(year, month, 1).getDay() + 6) % 7;
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const minD = parseKey(min);
  const maxD = parseKey(max);

  const celdas: (number | null)[] = [
    ...Array(firstWeekday).fill(null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];

  const disabledDay = (day: number) => {
    const d = new Date(year, month, day);
    if (minD && d < minD) return true;
    if (maxD && d > maxD) return true;
    return false;
  };

  const label = selected
    ? selected.toLocaleDateString("es-AR", { day: "2-digit", month: "short", year: "numeric" })
    : placeholder;

  return (
    <div ref={ref} className="relative mt-1">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={`flex items-center gap-2 w-full bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-lg px-3 py-1.5 text-sm transition-colors hover:border-gray-300 dark:hover:border-[#4a4a4c] ${
          selected ? "text-gray-900 dark:text-white" : "text-gray-400 dark:text-gray-500"
        }`}
      >
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="flex-shrink-0">
          <rect x="3" y="4" width="18" height="18" rx="2" />
          <path d="M16 2v4M8 2v4M3 10h18" />
        </svg>
        <span className="whitespace-nowrap">{label}</span>
      </button>

      {open && (
        <div className="absolute z-30 mt-2 w-64 bg-white dark:bg-[#1c1c1e] border border-gray-200 dark:border-[#3a3a3c] rounded-xl shadow-lg p-3">
          <div className="flex items-center justify-between mb-3">
            <button type="button" onClick={() => setView(new Date(year, month - 1, 1))}
              className="w-7 h-7 rounded-lg flex items-center justify-center text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-[#2c2c2e]">‹</button>
            <span className="text-sm font-semibold text-gray-900 dark:text-white">{MESES[month]} {year}</span>
            <button type="button" onClick={() => setView(new Date(year, month + 1, 1))}
              className="w-7 h-7 rounded-lg flex items-center justify-center text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-[#2c2c2e]">›</button>
          </div>

          <div className="grid grid-cols-7 gap-1 mb-1">
            {DIAS.map((d) => (
              <div key={d} className="text-center text-[11px] font-medium text-gray-400 dark:text-gray-500">{d}</div>
            ))}
          </div>

          <div className="grid grid-cols-7 gap-1">
            {celdas.map((day, i) =>
              day === null ? (
                <div key={`b-${i}`} />
              ) : (
                <button
                  key={day}
                  type="button"
                  disabled={disabledDay(day)}
                  onClick={() => { onChange(toKey(new Date(year, month, day))); setOpen(false); }}
                  className={`h-8 rounded-lg text-sm transition-colors disabled:opacity-30 disabled:cursor-not-allowed ${
                    value === toKey(new Date(year, month, day))
                      ? "bg-[#007aff] dark:bg-[#0a84ff] text-white font-semibold"
                      : "text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-[#2c2c2e]"
                  }`}
                >
                  {day}
                </button>
              )
            )}
          </div>

          {value && (
            <button
              type="button"
              onClick={() => { onChange(""); setOpen(false); }}
              className="mt-3 w-full text-xs text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 py-1"
            >
              Limpiar
            </button>
          )}
        </div>
      )}
    </div>
  );
}
