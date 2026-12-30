import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { adminApi } from "../../api/adminApi";
import { Btn, Card, Empty } from "../../components/admin/ui";
import { inr } from "../../utils/format";

const sum = (rows, k) => rows.reduce((t, r) => t + r[k], 0);
const monthName = (m) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-IN", { month: "short", year: "2-digit" });
const c = (n) => `rgb(var(--c-${n}))`;
const COLORS = ["light-primary", "light-secondary", "light-tertiary", "accent", "light-secondary-container", "light-primary-container"].map(c);
const SIZES = ["XS", "S", "M", "L", "XL", "XXL", "28", "30", "32", "34", "36", "38", "4Y", "6Y", "8Y", "10Y"];
const money = (v) => inr(Math.round(v));
const group = (rows, k, m = "revenue") => Object.entries(rows.reduce((t, r) => ({ ...t, [r[k]]: (t[r[k]] || 0) + r[m] }), {})).sort((a, b) => b[1] - a[1]);
const fade = (f, k, v) => ({ opacity: f[k] && f[k] !== v ? 0.3 : 1 });

function Tile({ title, span, empty, children }) {
  return (
    <Card className={`!p-3 flex flex-col gap-2 min-h-0 h-72 xl:h-auto ${span}`}>
      <h2 className="font-headline text-label-lg text-light-primary">{title}</h2>
      <div className="flex-1 min-h-0">{empty ? <Empty>No sales match these filters.</Empty> : children}</div>
    </Card>
  );
}

function Trend({ rows, f, pick }) {
  const months = [...new Set(rows.map((r) => r.month))].sort();
  const data = months.map((m) => { const x = rows.filter((r) => r.month === m); return [m, sum(x, "revenue"), sum(x, "revenue") - sum(x, "cost")]; });
  const max = Math.max(1, ...data.map((d) => d[1])), n = data.length;
  const pts = (i) => data.map((d, j) => `${((j + 0.5) / n) * 100},${100 - (Math.max(0, d[i]) / max) * 92}`).join(" ");
  return (
    <div className="h-full flex flex-col text-body-sm">
      <div className="relative flex-1 min-h-0">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 w-full h-full">
          <polygon points={`${50 / n},100 ${pts(1)} ${100 - 50 / n},100`} fill={COLORS[0]} opacity="0.12" />
          {[1, 2].map((i) => <polyline key={i} points={pts(i)} fill="none" stroke={COLORS[i - 1]} strokeWidth="2.5" vectorEffect="non-scaling-stroke" />)}
        </svg>
        <div className="absolute inset-0 flex">
          {data.map(([m, rev, profit]) => (
            <button key={m} type="button" aria-pressed={f.month === m} onClick={() => pick({ month: m })} title={`${monthName(m)}: revenue ${money(rev)}, profit ${money(profit)}`}
              className={`flex-1 relative hover:bg-light-primary/5 ${f.month === m ? "bg-light-secondary/15" : ""}`}>
              {[rev, profit].map((v, i) => <span key={i} className="absolute left-1/2 -translate-x-1/2 translate-y-1/2 w-2.5 h-2.5 rounded-full" style={{ bottom: `${(Math.max(0, v) / max) * 92}%`, background: COLORS[i] }} />)}
            </button>
          ))}
        </div>
      </div>
      <div className="flex">{data.map(([m, rev]) => <span key={m} className="flex-1 text-center truncate">{monthName(m)} · {money(rev)}</span>)}</div>
      <div className="flex justify-center gap-4"><span style={{ color: COLORS[0] }}>● Revenue</span><span style={{ color: COLORS[1] }}>● Profit</span></div>
    </div>
  );
}

function Donut({ rows, k, f, pick }) {
  const data = group(rows, k), total = data.reduce((t, d) => t + d[1], 0) || 1;
  let start = 0;
  return (
    <div className="h-full flex flex-col gap-1">
      <svg viewBox="0 0 42 42" className="flex-1 h-0 min-h-0 w-full" aria-hidden="true">
        <g transform="rotate(-90 21 21)">{data.map(([n, v], i) => {
          const share = (v / total) * 100, offset = -start;
          start += share;
          return <circle key={n} cx="21" cy="21" r="15.915" fill="none" stroke={COLORS[i % 6]} strokeWidth="7" strokeDasharray={`${share} ${100 - share}`} strokeDashoffset={offset} className="cursor-pointer" style={fade(f, k, n)} onClick={() => pick({ [k]: n })}><title>{`${n}: ${money(v)}`}</title></circle>;
        })}</g>
      </svg>
      <div className="flex flex-wrap justify-center gap-x-3 text-body-sm">
        {data.map(([n, v], i) => <button key={n} type="button" aria-pressed={f[k] === n} onClick={() => pick({ [k]: n })} style={fade(f, k, n)}><span style={{ color: COLORS[i % 6] }}>● </span>{n} {Math.round((v / total) * 100)}%</button>)}
      </div>
    </div>
  );
}

function Lollipop({ rows, f, pick }) {
  const data = group(rows, "product").slice(0, 8), max = data[0]?.[1] || 1;
  return (
    <div className="h-full flex flex-col text-body-sm">
      {data.map(([n, v]) => (
        <button key={n} type="button" aria-pressed={f.product === n} onClick={() => pick({ product: n })} style={fade(f, "product", n)} className="flex-1 min-h-0 grid grid-cols-[8rem_1fr_4.5rem] items-center gap-2 text-left hover:bg-light-surface-container">
          <span className="truncate" title={n}>{n}</span>
          <span className="relative h-0.5 mr-2" style={{ width: `${(v / max) * 95}%`, background: COLORS[0] }}><span className="absolute -right-1.5 -top-1 w-2.5 h-2.5 rounded-full" style={{ background: COLORS[1] }} /></span>
          <strong className="text-right tabular-nums">{money(v)}</strong>
        </button>
      ))}
    </div>
  );
}

function Heatmap({ rows, f, pick }) {
  const uniq = (k) => [...new Set(rows.map((r) => r[k]))];
  const rank = (s) => (SIZES.indexOf(s) + 1 || 99);
  const sizes = uniq("size").sort((a, b) => rank(a) - rank(b)), cats = uniq("category").sort();
  const qty = (cat, size) => sum(rows.filter((r) => r.category === cat && r.size === size), "qty");
  const max = Math.max(1, ...cats.flatMap((a) => sizes.map((s) => qty(a, s))));
  return (
    <div className="h-full grid gap-0.5 text-body-sm" style={{ gridTemplateColumns: `3.5rem repeat(${sizes.length}, minmax(0, 1fr))`, gridTemplateRows: `repeat(${cats.length}, minmax(0, 1fr)) auto` }}>
      {cats.flatMap((cat) => [<span key={cat} className="self-center truncate">{cat}</span>, ...sizes.map((size) => {
        const v = qty(cat, size), off = (f.size && f.size !== size) || (f.category && f.category !== cat);
        return <button key={cat + size} type="button" disabled={!v} onClick={() => pick({ category: cat, size })} title={`${cat} ${size}: ${v} units`} className="relative rounded bg-light-surface-container overflow-hidden" style={{ opacity: off ? 0.3 : 1 }}>
          <span className="absolute inset-0" style={{ background: COLORS[0], opacity: v ? 0.15 + (v / max) * 0.85 : 0 }} />
          <span className={`relative ${v / max > 0.45 ? "text-light-on-primary" : ""}`}>{v || ""}</span>
        </button>;
      })])}
      <span />{sizes.map((s) => <span key={s} className="text-center truncate">{s}</span>)}
    </div>
  );
}

function split(data, x, y, w, h) {
  if (data.length < 2) return data.map(([n, v]) => ({ n, v, x, y, w, h }));
  const total = data.reduce((t, d) => t + d[1], 0);
  let i = 0, part = 0;
  while (i < data.length - 1 && part < total / 2) part += data[i++][1];
  const r = part / total;
  return w > h * 1.6
    ? [...split(data.slice(0, i), x, y, w * r, h), ...split(data.slice(i), x + w * r, y, w * (1 - r), h)]
    : [...split(data.slice(0, i), x, y, w, h * r), ...split(data.slice(i), x, y + h * r, w, h * (1 - r))];
}

function Treemap({ rows, f, pick }) {
  return (
    <div className="relative h-full">
      {split(group(rows, "type"), 0, 0, 100, 100).map((b, i) => (
        <button key={b.n} type="button" aria-pressed={f.type === b.n} onClick={() => pick({ type: b.n })} title={`${b.n}: ${money(b.v)}`}
          className="absolute overflow-hidden rounded border-2 border-light-surface-container-lowest text-white text-body-sm leading-tight p-1"
          style={{ left: `${b.x}%`, top: `${b.y}%`, width: `${b.w}%`, height: `${b.h}%`, background: COLORS[[0, 1, 2, 5][i % 4]], ...fade(f, "type", b.n) }}>
          {b.w > 14 && b.h > 18 && <>{b.n}<br />{money(b.v)}</>}
        </button>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [facts, setFacts] = useState(null);
  const [stock, setStock] = useState(null);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({});
  const load = useCallback(() => {
    adminApi.facts().then(setFacts).catch(() => setError("Unable to load analytics. Check that the backend is running."));
    adminApi.dashboard().then(setStock).catch(() => {});
  }, []);
  useEffect(() => { load(); window.addEventListener("hs-data-changed", load); return () => window.removeEventListener("hs-data-changed", load); }, [load]);
  const pick = (sel) => setFilters((f) => {
    const next = { ...f }, same = Object.entries(sel).every(([k, v]) => f[k] === v);
    Object.entries(sel).forEach(([k, v]) => { if (same) delete next[k]; else next[k] = v; });
    return next;
  });
  const match = useCallback((skip) => (facts || []).filter((r) => Object.entries(filters).every(([k, v]) => k === skip || r[k] === v)), [facts, filters]);
  const rows = useMemo(() => match(), [match]);
  if (!facts) return <p className="py-section text-center">{error || "Loading analytics…"}</p>;
  const revenue = sum(rows, "revenue"), profit = revenue - sum(rows, "cost"), orders = new Set(rows.map((r) => r.order)).size;
  const kpis = [["Revenue", inr(Math.round(revenue))], ["Gross profit", inr(Math.round(profit))], ["Profit margin", `${revenue ? ((profit / revenue) * 100).toFixed(1) : 0}%`],
    ["Orders", orders], ["Units sold", sum(rows, "qty")], ["Average order value", inr(orders ? Math.round(revenue / orders) : 0)]];
  const active = Object.entries(filters);
  const tile = (k) => { const data = match(k); return { rows: data, f: filters, pick }; };
  const empty = (k) => !match(k).length;
  return (
    <div className="flex flex-col gap-2 xl:h-[calc(100vh-5.5rem)] xl:min-h-[580px]">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="font-headline text-headline-sm text-light-primary">Sales dashboard</h1>
        {active.map(([k, v]) => <Btn key={k} kind="ghost" onClick={() => pick({ [k]: v })} aria-label={`Remove filter ${v}`}>{k === "month" ? monthName(v) : v} ✕</Btn>)}
        {active.length > 0 && <Btn kind="ghost" onClick={() => setFilters({})}>Clear all</Btn>}
        {stock && <Link to="/admin-panel/stocks" className="ml-auto text-body-sm underline">Stock now: {stock.units_in_stock} units, {stock.low_stock} low, {stock.out_of_stock} out of stock</Link>}
      </div>
      <section className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2">
        {kpis.map(([l, v], i) => <Card key={l} className={`!px-3 !py-2 border-t-4 ${i % 2 ? "!border-t-light-secondary" : "!border-t-light-primary"}`}><div className="text-label-md text-light-on-surface-variant">{l}</div><strong className="font-headline text-headline-sm tabular-nums text-light-primary">{v}</strong></Card>)}
      </section>
      <div className="grid gap-2 xl:flex-1 xl:min-h-0 xl:grid-cols-12 xl:grid-rows-2">
        <Tile title="Revenue and profit by month" span="xl:col-span-6" empty={empty("month")}><Trend {...tile("month")} /></Tile>
        <Tile title="Revenue by category" span="xl:col-span-3" empty={empty("category")}><Donut k="category" {...tile("category")} /></Tile>
        <Tile title="Payment method" span="xl:col-span-3" empty={empty("payment")}><Donut k="payment" {...tile("payment")} /></Tile>
        <Tile title="Top 8 products" span="xl:col-span-4" empty={empty("product")}><Lollipop {...tile("product")} /></Tile>
        <Tile title="Units by size and category" span="xl:col-span-4" empty={empty("size")}><Heatmap {...tile("size")} /></Tile>
        <Tile title="Revenue by product type" span="xl:col-span-4" empty={empty("type")}><Treemap {...tile("type")} /></Tile>
      </div>
    </div>
  );
}
