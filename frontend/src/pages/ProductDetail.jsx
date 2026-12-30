import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useParams } from "react-router-dom";
import { api, errorText } from "../api/chatApi";
import ProductCard from "../components/ProductCard";
import { useCart } from "../context/CartContext";
import { inr } from "../utils/format";

const input = "w-full rounded-lg bg-light-surface-container-lowest border-light-outline-variant text-body-md focus:border-light-primary focus:ring-light-primary";

export function SizeFinderRedirect() {
  const [id, setId] = useState(null);
  useEffect(() => { api.products({ limit: 1 }).then((r) => setId(r[0]?.id ?? 0)).catch(() => setId(0)); }, []);
  if (id === null) return <p className="py-section text-center text-light-on-surface-variant">Loading size finder…</p>;
  return id ? <Navigate to={`/product/${id}#size-finder`} replace /> : <Navigate to="/" replace />;
}

export default function ProductDetail() {
  const { id } = useParams();
  const { hash } = useLocation();
  const { add } = useCart();
  const [p, setP] = useState(null);
  const [related, setRelated] = useState([]);
  const [size, setSize] = useState("");
  const [err, setErr] = useState("");
  const [form, setForm] = useState({ height_cm: "", weight_kg: "", chest_cm: "", fit_preference: "regular" });
  const [rec, setRec] = useState(null);
  const [recErr, setRecErr] = useState("");

  useEffect(() => {
    setP(null); setSize(""); setRec(null); setErr("");
    api.product(id).then(setP).catch(() => setErr("We couldn't find that product."));
    api.recommendations(id).then(setRelated).catch(() => {});
  }, [id]);

  useEffect(() => {
    if (p && hash === "#size-finder") setTimeout(() => document.getElementById("size-finder")?.scrollIntoView({ behavior: "smooth" }), 100);
  }, [p, hash]);

  if (err) return <div className="py-section text-center"><p className="font-headline text-headline-md">{err}</p><Link to="/" className="text-light-secondary underline">Back to catalog</Link></div>;
  if (!p) return <p className="py-section text-center text-light-on-surface-variant">Loading…</p>;

  const chosen = p.variants.find((v) => v.size === size);
  const submit = async (e) => {
    e.preventDefault(); setRecErr(""); setRec(null);
    try {
      setRec(await api.sizeRecommendation({ category: p.category, product_id: p.id, ...form, chest_cm: form.chest_cm || undefined }));
    } catch (er) { setRecErr(errorText(er)); }
  };
  const pickRec = () => {
    const v = p.variants.find((x) => [rec.size, rec.alt_size].includes(x.size) && x.stock > 0);
    if (v) { setSize(v.size); document.getElementById("buy-box")?.scrollIntoView({ behavior: "smooth", block: "center" }); }
  };

  return (
    <div className="flex flex-col gap-section">
      <nav aria-label="Breadcrumb" className="text-body-sm text-light-on-surface-variant">
        <Link to="/" className="hover:underline">Catalog</Link> / <span>{p.category}</span> / <span>{p.sub_category}</span> / <span className="text-light-on-surface">{p.name}</span>
      </nav>

      <div className="grid md:grid-cols-2 gap-gutter-xl">
        <div className="rounded-xl overflow-hidden bg-light-surface-container border border-light-outline-variant aspect-[3/4]">
          <img src={p.image} alt={p.name} className="w-full h-full object-cover" />
        </div>
        <div id="buy-box" className="flex flex-col gap-gutter-md">
          <div className="flex flex-wrap gap-2">
            <span className="px-3 py-1 rounded-full bg-light-surface-container text-label-md text-light-primary">{p.category} · {p.sub_category}</span>
            {p.badge && <span className="px-3 py-1 rounded-full bg-light-secondary-container text-label-md text-light-on-secondary-container">{p.badge}</span>}
          </div>
          <h1 className="font-display text-headline-lg">{p.name}</h1>
          <p className="text-headline-md font-headline text-light-secondary tabular-nums">{inr(p.price)} <span className="text-body-sm text-light-on-surface-variant font-body">incl. taxes · free shipping</span></p>
          <p className="text-body-lg text-light-on-surface-variant">{p.description}</p>
          <p className="flex items-center gap-2 text-body-md"><span className="w-4 h-4 rounded-full border border-light-outline-variant" style={{ background: p.colour_hex }} />{p.colour} · by {p.brand}, {p.city}</p>

          <div>
            <p className="text-label-lg pb-2">Select size</p>
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Size">
              {p.variants.map((v) => (
                <button key={v.id} type="button" role="radio" aria-checked={size === v.size} disabled={v.stock === 0} onClick={() => setSize(v.size)}
                  className={`min-w-12 px-4 py-2 rounded-full text-label-lg border transition-colors duration-state-change ${v.stock === 0 ? "opacity-40 line-through border-light-outline-variant" : size === v.size ? "bg-light-primary text-light-on-primary border-light-primary" : "border-light-outline-variant hover:bg-light-surface-container"}`}>{v.size}</button>
              ))}
            </div>
            <p className="pt-2 text-body-sm text-light-on-surface-variant min-h-5" aria-live="polite">
              {chosen ? `${chosen.stock <= 3 ? `Only ${chosen.stock} left · ` : `${chosen.stock} in stock · `}SKU ${chosen.sku}` : "Sold-out sizes are crossed out."}
            </p>
          </div>

          <div className="flex flex-wrap gap-3">
            <button type="button" disabled={!size} onClick={() => add(p, size)} className="px-8 py-3 rounded-full bg-light-secondary text-light-on-secondary text-label-lg hover:opacity-90 disabled:opacity-40">{size ? `Add size ${size} to bag` : "Choose a size"}</button>
            <button type="button" onClick={() => document.getElementById("size-finder")?.scrollIntoView({ behavior: "smooth" })} className="px-6 py-3 rounded-full border border-light-outline text-label-lg text-light-primary hover:bg-light-surface-container">Check my size</button>
          </div>
        </div>
      </div>

      <section id="size-finder" className="scroll-mt-28 grid lg:grid-cols-2 gap-gutter-xl">
        <div className="rounded-xl bg-light-surface-container-low border border-light-outline-variant p-gutter-lg">
          <h2 className="font-headline text-headline-md flex items-center gap-2"><span className="material-symbols-outlined text-light-primary">straighten</span>AI Size Finder</h2>
          <p className="text-body-md text-light-on-surface-variant pb-gutter-md">Tell us your measurements and we'll match them to our {p.category} size chart.</p>
          <form onSubmit={submit} className="grid grid-cols-2 gap-gutter-md">
            <label className="text-label-md">Height (cm)<input required type="number" min="70" max="230" inputMode="decimal" className={input} value={form.height_cm} onChange={(e) => setForm({ ...form, height_cm: e.target.value })} placeholder="165" /></label>
            <label className="text-label-md">Weight (kg)<input required type="number" min="8" max="250" inputMode="decimal" className={input} value={form.weight_kg} onChange={(e) => setForm({ ...form, weight_kg: e.target.value })} placeholder="58" /></label>
            <label className="text-label-md">Chest (cm, optional)<input type="number" min="40" max="160" className={input} value={form.chest_cm} onChange={(e) => setForm({ ...form, chest_cm: e.target.value })} /></label>
            <label className="text-label-md">Fit
              <select className={input} value={form.fit_preference} onChange={(e) => setForm({ ...form, fit_preference: e.target.value })}><option value="slim">Slim</option><option value="regular">Regular</option><option value="relaxed">Relaxed</option></select>
            </label>
            <button className="col-span-2 py-2.5 rounded-full bg-light-primary text-light-on-primary text-label-lg hover:bg-light-primary-container">Find my size</button>
          </form>
          {recErr && <p className="mt-3 p-3 rounded-lg bg-light-error-container text-light-on-error-container text-body-md">{recErr}</p>}
          {rec && (
            <div className="mt-4 p-4 rounded-lg bg-light-surface-container-lowest border border-light-outline-variant text-center hs-pop" aria-live="polite">
              <p className="text-label-md text-light-on-surface-variant">Best fit</p>
              <p className="font-display text-display-lg-mobile text-light-primary">{rec.size}{rec.alt_size ? ` / ${rec.alt_size}` : ""}</p>
              <p className="text-body-sm text-light-on-surface-variant">{rec.note}</p>
              <p className={`text-label-md pt-1 ${rec.product_units ? "text-success" : "text-light-error"}`}>{rec.product_units ? `${rec.product_units} in stock in this size` : "Sold out in this size"}</p>
              {rec.product_units > 0 && <button type="button" onClick={pickRec} className="mt-2 px-5 py-1.5 rounded-full bg-light-secondary text-light-on-secondary text-label-md">Select this size</button>}
            </div>
          )}
        </div>
        <div className="rounded-xl bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg overflow-x-auto">
          <h2 className="font-headline text-headline-md pb-gutter-md">{p.category} size chart (cm)</h2>
          <table className="w-full text-body-md tabular-nums">
            <thead><tr className="text-left text-label-md text-light-on-surface-variant border-b border-light-outline-variant"><th className="py-2">Size</th><th>Chest</th><th>Waist</th><th>Hip</th><th>Height</th></tr></thead>
            <tbody>{p.size_chart.map((r) => (
              <tr key={r.size} className={`border-b border-light-outline-variant/60 ${rec?.size === r.size ? "bg-light-secondary-container/30" : ""}`}>
                <td className="py-2 font-bold">{r.size}{r.alt_size ? ` / ${r.alt_size}` : ""}</td><td>{r.chest}</td><td>{r.waist}</td><td>{r.hip}</td><td>{r.height}</td></tr>))}</tbody>
          </table>
        </div>
      </section>

      {related.length > 0 && (
        <section>
          <h2 className="font-headline text-headline-md pb-gutter-md">You may also like</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-lg">{related.map((r) => <ProductCard key={r.id} product={r} />)}</div>
        </section>
      )}
    </div>
  );
}
