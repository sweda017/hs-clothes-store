import { useCallback, useEffect, useState } from "react";
import { adminApi, adminError } from "../../api/adminApi";
import { Badge, Btn, Card, Empty, Field, Kpi, Page, inputCls, useAdmin } from "../../components/admin/ui";
import { inr } from "../../utils/format";

const LABEL = { in: "In stock", low: "Low stock", out: "Out of stock" };

function AddStock({ onDone }) {
  const { say } = useAdmin();
  const [products, setProducts] = useState([]);
  const [f, setF] = useState({ product: "", size: "", quantity: "" });
  useEffect(() => { adminApi.products().then((d) => setProducts(d.results)); }, []);
  const p = products.find((x) => String(x.id) === String(f.product));
  const submit = async (e) => {
    e.preventDefault();
    if (!p) return say("Choose a product first", "error");
    const v = p.variants.find((x) => x.size.toLowerCase() === f.size.trim().toLowerCase());
    try {
      if (v) await adminApi.setStock(v.id, { delta: Number(f.quantity) });
      else await adminApi.addVariant(p.id, { size: f.size.trim(), quantity: f.quantity });
      say(v ? `Added ${f.quantity} units to ${p.name} (${v.size})` : `New size ${f.size} added to ${p.name}`);
      setF({ ...f, size: "", quantity: "" }); adminApi.products().then((d) => setProducts(d.results)); onDone();
    } catch (er) { say(adminError(er), "error"); }
  };
  return (
    <Card>
      <form onSubmit={submit} className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md items-end">
        <h2 className="font-headline text-headline-sm sm:col-span-2 lg:col-span-4">Add stock or a new size</h2>
        <Field label="Product"><select required className={inputCls} value={f.product} onChange={(e) => setF({ ...f, product: e.target.value })}><option value="">Choose…</option>{products.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
        <Field label="Size (existing adds stock, new creates it)"><input required className={inputCls} list="sizes" value={f.size} onChange={(e) => setF({ ...f, size: e.target.value })} placeholder="M" /><datalist id="sizes">{(p?.variants || []).map((v) => <option key={v.id} value={v.size} />)}</datalist></Field>
        <Field label="Units"><input required type="number" min="0" className={inputCls} value={f.quantity} onChange={(e) => setF({ ...f, quantity: e.target.value })} /></Field>
        <button type="submit" className="px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg hover:bg-light-primary-container">Add to stock</button>
      </form>
    </Card>
  );
}

export default function Stocks() {
  const { say } = useAdmin();
  const [data, setData] = useState({ results: [], kpis: {} });
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [edit, setEdit] = useState({});
  const load = useCallback(() => adminApi.stocks({ q, status }).then(setData).catch(() => {}), [q, status]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  const change = async (id, body) => { try { await adminApi.setStock(id, body); load(); } catch (e) { say(adminError(e), "error"); } };
  const exportCsv = async () => {
    const url = URL.createObjectURL(await adminApi.exportStock());
    Object.assign(document.createElement("a"), { href: url, download: "hs-stock.csv" }).click(); URL.revokeObjectURL(url); say("Stock CSV downloaded");
  };
  const k = data.kpis;
  return (
    <Page title="Stocks & Variant Inventory" subtitle="Live stock for every size and colour. Updates reach the website and chatbot immediately."
      action={<Btn onClick={exportCsv}><span className="material-symbols-outlined text-[18px]" aria-hidden="true">download</span>Export Stock CSV</Btn>}>
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <Kpi label="Total variant SKUs" value={k.skus ?? "–"} /><Kpi label="Units in stock" value={k.units ?? "–"} tone="text-light-on-surface" />
        <Kpi label="Low stock (≤3 units)" value={k.low ?? "–"} tone="text-light-secondary" /><Kpi label="Out of stock" value={k.out ?? "–"} tone="text-light-error" />
      </section>
      <AddStock onDone={load} />
      <div className="rounded-lg bg-light-surface-container-low border border-light-outline-variant p-3 flex flex-wrap items-center gap-3">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by SKU or product name…" aria-label="Filter stock" className={`${inputCls} w-64 !rounded-full`} />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status" className={`${inputCls} !rounded-full`}><option value="all">All statuses</option><option value="in">In stock</option><option value="low">Low stock</option><option value="out">Out of stock</option></select>
      </div>
      <Card className="!p-0 overflow-hidden"><div className="overflow-x-auto">
        <table className="w-full text-left text-body-md">
          <thead className="bg-light-surface-container text-label-md text-light-on-surface-variant"><tr>{["SKU", "Product", "Category", "Size / Colour", "Price", "Status", "Stock qty"].map((h) => <th key={h} className={`px-4 py-3 ${h === "Stock qty" ? "text-right" : ""}`}>{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-outline-variant tabular-nums">
            {data.results.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-2.5 font-mono text-mono-md text-light-primary">{r.sku}</td>
                <td className="px-4 py-2.5 font-bold">{r.product}{r.hidden && <span className="ml-2 text-label-sm text-light-on-surface-variant">(hidden)</span>}</td>
                <td className="px-4 py-2.5 text-light-on-surface-variant">{r.category}</td>
                <td className="px-4 py-2.5">{r.size} · {r.colour}</td>
                <td className="px-4 py-2.5">{inr(r.price)}</td>
                <td className="px-4 py-2.5"><Badge tone={r.status}>{LABEL[r.status]}</Badge></td>
                <td className="px-4 py-2.5 text-right">
                  <div className="inline-flex items-center gap-1.5">
                    <button type="button" aria-label="Decrease stock" onClick={() => change(r.id, { delta: -1 })} className="w-7 h-7 rounded-full border border-light-outline-variant hover:bg-light-surface-container">−</button>
                    <input aria-label={`Stock for ${r.sku}`} type="number" min="0" className="w-16 text-center rounded-md border border-light-outline-variant py-1 bg-light-surface-container-lowest"
                      value={edit[r.id] ?? r.stock} onChange={(e) => setEdit({ ...edit, [r.id]: e.target.value })}
                      onBlur={() => { if (edit[r.id] !== undefined && Number(edit[r.id]) !== r.stock) change(r.id, { quantity: Number(edit[r.id]) }); setEdit(({ [r.id]: _, ...rest }) => rest); }}
                      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
                    <button type="button" aria-label="Increase stock" onClick={() => change(r.id, { delta: 1 })} className="w-7 h-7 rounded-full border border-light-outline-variant hover:bg-light-surface-container">+</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!data.results.length && <Empty>No stock lines match.</Empty>}
      </div></Card>
    </Page>
  );
}
