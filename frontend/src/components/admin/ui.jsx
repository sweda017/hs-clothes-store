import { createContext, useCallback, useContext, useState } from "react";

const Ctx = createContext({ say: () => {} });
export const useAdmin = () => useContext(Ctx);

export function AdminProvider({ children }) {
  const [toast, setToast] = useState(null);
  const say = useCallback((message, kind = "ok") => { const id = Date.now(); setToast({ id, message, kind }); setTimeout(() => setToast((t) => (t?.id === id ? null : t)), 3500); }, []);
  return (
    <Ctx.Provider value={{ say }}>
      {children}
      {toast && <div role="status" className={`hs-pop fixed left-1/2 -translate-x-1/2 bottom-24 sm:bottom-6 z-50 max-w-[92vw] px-4 py-2.5 rounded-full shadow-lg text-body-md ${toast.kind === "error" ? "bg-light-error text-light-on-error" : "bg-light-inverse-surface text-light-inverse-on-surface"}`}>{toast.message}</div>}
    </Ctx.Provider>
  );
}

export const Page = ({ title, subtitle, action, children }) => (
  <div className="flex flex-col gap-gutter-lg">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="font-headline text-headline-lg text-light-on-surface">{title}</h1>{subtitle && <p className="text-body-md text-light-on-surface-variant">{subtitle}</p>}</div>
      {action}
    </div>
    {children}
  </div>
);

export const Kpi = ({ label, value, tone = "" }) => (
  <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-4 flex flex-col gap-1">
    <span className="text-label-md text-light-on-surface-variant">{label}</span>
    <span className={`font-headline text-headline-md tabular-nums ${tone || "text-light-primary"}`}>{value}</span>
  </div>
);

const TONES = { in: "bg-light-surface-container text-light-primary", low: "bg-light-secondary-container text-light-on-secondary-container", out: "bg-light-error-container text-light-on-error-container" };
export const Badge = ({ tone = "in", children }) => <span className={`px-2.5 py-0.5 rounded-full text-label-sm whitespace-nowrap ${TONES[tone] || TONES.in}`}>{children}</span>;

export const Btn = ({ kind = "primary", className = "", ...p }) => (
  <button type="button" {...p} className={`inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-full text-label-lg transition-colors duration-state-change disabled:opacity-50 ${kind === "primary" ? "bg-light-primary text-light-on-primary hover:bg-light-primary-container" : kind === "danger" ? "bg-light-error-container text-light-on-error-container hover:opacity-80" : "bg-light-surface-container-lowest text-light-primary border border-light-outline-variant hover:bg-light-surface-container"} ${className}`} />
);

export const Field = ({ label, children, className = "" }) => (
  <label className={`flex flex-col gap-1 text-label-md text-light-on-surface-variant ${className}`}>{label}{children}</label>
);
export const inputCls = "rounded-lg bg-light-surface-container-lowest border border-light-outline-variant text-body-md text-light-on-surface px-3 py-2 focus:border-light-primary focus:ring-1 focus:ring-light-primary";
export const Card = ({ className = "", ...p }) => <section {...p} className={`rounded-2xl shadow-sm bg-light-surface-container-lowest border border-light-outline-variant p-5 ${className}`} />;
export const Empty = ({ children }) => <p className="py-8 text-center text-body-md text-light-on-surface-variant">{children}</p>;

export function Bars({ data, format = (v) => v, height = 120 }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div className="flex items-end gap-1" style={{ height }} role="img" aria-label="Bar chart">
      {data.map((d, i) => (
        <div key={i} className="flex-1 min-w-0 flex flex-col justify-end h-full group relative">
          <div className="w-full rounded-t bg-light-secondary-container group-hover:bg-light-secondary transition-colors" style={{ height: `${Math.max(2, (d.value / max) * 100)}%` }} title={`${d.label}: ${format(d.value)}`} />
        </div>
      ))}
    </div>
  );
}
