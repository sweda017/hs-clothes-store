import { useCallback, useEffect, useState } from "react";
import { adminApi, adminError } from "../../api/adminApi";
import { Badge, Btn, Card, Empty, Field, Page, inputCls, useAdmin } from "../../components/admin/ui";
import { inr } from "../../utils/format";

const BLANK = { name: "", category: "Women", sub_category: "", brand: "HS Originals", colour: "", price: "", cost_price: "", sizes: "", badge: "", description: "" };

function ProductForm({ initial, categories, onSaved, onCancel }) {
  const { say } = useAdmin();
  const editing = !!initial?.id;
  const [f, setF] = useState(initial ? { ...BLANK, ...initial, colour: initial.colour } : BLANK);
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setBusy(true);
    try {
      const body = { name: f.name, category: f.category, sub_category: f.sub_category, brand: f.brand, colour: f.colour, price: f.price, cost_price: f.cost_price, badge: f.badge, description: f.description, image: file };
      if (editing) await adminApi.editProduct(initial.id, body); else await adminApi.addProduct({ ...body, sizes: f.sizes });
      say(editing ? "Product updated" : "Product added to the store"); onSaved();
    } catch (er) { say(adminError(er), "error"); } finally { setBusy(false); }
  };
  return (
    <Card>
      <form onSubmit={submit} className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <h2 className="font-headline text-headline-sm sm:col-span-2 lg:col-span-4">{editing ? `Edit ${initial.name}` : "Add a new product"}</h2>
        <Field label="Product name" className="lg:col-span-2"><input required className={inputCls} value={f.name} onChange={set("name")} placeholder="Green Linen Kurta" /></Field>
        <Field label="Category"><select className={inputCls} value={f.category} onChange={set("category")}>{["Women", "Men", "Kids"].map((c) => <option key={c}>{c}</option>)}</select></Field>
        <Field label="Type (Dresses, Jeans…)"><input required className={inputCls} list="types" value={f.sub_category} onChange={set("sub_category")} /><datalist id="types">{(categories[f.category] || []).map((t) => <option key={t} value={t} />)}</datalist></Field>
        <Field label="Selling price (₹)"><input required type="number" min="0" className={inputCls} value={f.price} onChange={set("price")} /></Field>
        <Field label="Cost price (₹) – for profit"><input type="number" min="0" className={inputCls} value={f.cost_price} onChange={set("cost_price")} /></Field>
        <Field label="Main colour"><input className={inputCls} value={f.colour} onChange={set("colour")} placeholder="Black" /></Field>
        <Field label="Brand"><input className={inputCls} value={f.brand} onChange={set("brand")} /></Field>
        {!editing && <Field label="Sizes & stock (S:5, M:10)" className="lg:col-span-2"><input required className={inputCls} value={f.sizes} onChange={set("sizes")} placeholder="S:5, M:10, L:8" /></Field>}
        <Field label="Badge (optional)"><input className={inputCls} value={f.badge} onChange={set("badge")} placeholder="New / Bestseller" /></Field>
        <Field label="Photo"><input type="file" accept="image/*" className="text-body-sm" onChange={(e) => setFile(e.target.files[0])} /></Field>
        <Field label="Description" className="sm:col-span-2 lg:col-span-4"><textarea rows={2} className={inputCls} value={f.description} onChange={set("description")} /></Field>
        <div className="sm:col-span-2 lg:col-span-4 flex gap-2"><button type="submit" disabled={busy} className="px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg disabled:opacity-50">{busy ? "Saving…" : editing ? "Save changes" : "Add product"}</button><Btn kind="ghost" onClick={onCancel}>Cancel</Btn></div>
      </form>
    </Card>
  );
}

export default function Catalog() {
  const { say } = useAdmin();
  const [data, setData] = useState({ results: [], categories: {} });
  const [q, setQ] = useState("");
  const [tab, setTab] = useState("All");
  const [form, setForm] = useState(null); // null | {} (new) | product (edit)
  const load = useCallback(() => adminApi.products(q).then(setData).catch(() => {}), [q]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  useEffect(() => { window.addEventListener("hs-data-changed", load); return () => window.removeEventListener("hs-data-changed", load); }, [load]);
  const toggle = async (p) => {
    if (p.is_active && !window.confirm(`Hide "${p.name}" from the store? Sales history is kept.`)) return;
    try { await adminApi.setActive(p.id, !p.is_active); say(p.is_active ? "Product hidden" : "Product is live again"); load(); } catch (e) { say(adminError(e), "error"); }
  };
  const shown = data.results.filter((p) => tab === "All" || p.category === tab);
  return (
    <Page title="Catalog management" subtitle="Add products, change prices and photos. Changes show on the website straight away."
      action={<Btn onClick={() => setForm({})}><span className="material-symbols-outlined text-[18px]" aria-hidden="true">add</span>Add product</Btn>}>
      {form && <ProductForm key={form.id || "new"} initial={form.id ? form : null} categories={data.categories} onCancel={() => setForm(null)} onSaved={() => { setForm(null); load(); }} />}
      <div className="flex flex-wrap items-center gap-2">
        {["All", "Women", "Men", "Kids"].map((c) => <button key={c} type="button" aria-pressed={tab === c} onClick={() => setTab(c)} className={`px-4 py-1.5 rounded-full text-label-md font-bold border ${tab === c ? "bg-light-primary text-light-on-primary border-light-primary" : "bg-light-surface-container-lowest border-light-outline-variant"}`}>{c}</button>)}
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search products or categories…" aria-label="Search products" className={`${inputCls} !rounded-full w-full sm:w-72 sm:ml-auto`} />
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 tabular-nums">
        {shown.map((p) => (
          <Card key={p.id} className={`!p-0 overflow-hidden flex flex-col ${p.is_active ? "" : "opacity-60"}`}>
            <div className="relative h-52 bg-light-surface-container">
              {p.image && <img src={p.image} alt="" className="w-full h-full object-contain" />}
              {p.discount_percent > 0 && <span className="absolute top-2 right-2"><Badge tone="low">{p.discount_percent}% off</Badge></span>}
            </div>
            <div className="p-4 flex flex-col gap-2 flex-1">
              <div className="flex justify-between items-center gap-2 text-body-sm text-light-on-surface-variant"><span>{p.category} › {p.sub_category}</span><Badge tone={!p.is_active || p.total_stock === 0 ? "out" : p.total_stock <= 6 ? "low" : "in"}>{!p.is_active ? "Hidden" : p.total_stock === 0 ? "Out of stock" : "Live"}</Badge></div>
              <h2 className="font-headline text-headline-sm text-light-primary">{p.name}</h2>
              <p className="text-body-sm text-light-on-surface-variant">{p.brand} · {p.colour}</p>
              <dl className="grid grid-cols-4 gap-1 text-body-sm">
                {[["Price", inr(p.price)], ["Discount", p.discount_percent ? `${p.discount_percent}%` : "—"], ["Cost", p.cost_price ? inr(p.cost_price) : "not set"], ["Stock", p.total_stock]].map(([k, v]) => <div key={k}><dt className="text-light-on-surface-variant">{k}</dt><dd className="font-bold">{v}</dd></div>)}
              </dl>
              {p.discount_percent > 0 && <p className="text-body-sm font-bold text-light-secondary">Sells at {inr(p.sale_price)}</p>}
              <div className="mt-auto flex gap-2 justify-end"><Btn kind="ghost" onClick={() => { setForm(p); window.scrollTo(0, 0); }}>Edit</Btn><Btn kind={p.is_active ? "danger" : "ghost"} onClick={() => toggle(p)}>{p.is_active ? "Hide" : "Show"}</Btn></div>
            </div>
          </Card>
        ))}
      </div>
      {!shown.length && <Empty>No products found.</Empty>}
    </Page>
  );
}
