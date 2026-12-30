import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/chatApi";
import ProductCard from "../components/ProductCard";
import config from "../config/clothing.config";
import { useChat } from "../hooks/useChat";

const TABS = ["All", "Women", "Men", "Kids"];
const select = "rounded-full bg-light-surface-container-lowest border-light-outline-variant text-body-md py-2 pl-4 pr-9 focus:border-light-primary focus:ring-light-primary";

export default function Home() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") || "";
  const [tab, setTab] = useState("All");
  const [size, setSize] = useState("");
  const [colour, setColour] = useState("");
  const [price, setPrice] = useState("all");
  const [items, setItems] = useState(null);
  const [allColours, setAllColours] = useState([]);
  const [error, setError] = useState("");
  const { openChat } = useChat();

  useEffect(() => { api.products({}).then((all) => setAllColours([...new Set(all.map((p) => p.colour))].sort())).catch(() => {}); }, []);

  useEffect(() => {
    const pr = config.prices.find((p) => p.value === price) || {};
    const t = setTimeout(() => {
      api.products({ q, category: tab === "All" ? "" : tab, size, colour, min_price: pr.min ?? "", max_price: pr.max ?? "" })
        .then((r) => { setItems(r); setError(""); })
        .catch(() => setError("We couldn't load the catalogue. Is the backend running?"));
    }, 180);
    return () => clearTimeout(t);
  }, [q, tab, size, colour, price]);

  const hero = useMemo(() => "/media/products/hero.png", []);
  const reset = () => { setTab("All"); setSize(""); setColour(""); setPrice("all"); setParams({}); };

  return (
    <div className="flex flex-col gap-section">
      <section className="grid md:grid-cols-12 gap-gutter-lg items-stretch rounded-xl overflow-hidden bg-light-surface-container-low border border-light-outline-variant">
        <div className="md:col-span-7 p-gutter-xl flex flex-col justify-center gap-gutter-md">
          <span className="self-start px-3 py-1 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-md">Designed in Chennai · Men, Women &amp; Kids</span>
          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-light-primary">Everyday clothes, tailored for Chennai living.</h1>
          <p className="text-body-lg text-light-on-surface-variant max-w-xl">Breathable cottons, handloom linens and honest denim from HS Clothes Store. Ask our AI Style Concierge for the right size, track orders or start an easy return — all in one chat.</p>
          <div className="flex flex-wrap gap-3">
            <a href="#catalog" className="px-6 py-2.5 rounded-full bg-light-primary text-light-on-primary text-label-lg hover:bg-light-primary-container">Shop the catalog</a>
            <button type="button" onClick={openChat} className="px-6 py-2.5 rounded-full border border-light-outline text-label-lg text-light-primary hover:bg-light-surface-container inline-flex items-center gap-2">
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">smart_toy</span>Ask the Style Concierge
            </button>
          </div>
        </div>
        <div className="md:col-span-5 min-h-[260px] bg-light-surface-container">
          <img src={hero} alt="HS Clothes Store rail of kurtas, dress and overshirt" className="w-full h-full object-cover" />
        </div>
      </section>

      <section aria-label="Shop by category" className="grid sm:grid-cols-3 gap-gutter-md">
        {[["Women", "Dresses, kurtas & skirts", "black_dress.jpg"], ["Men", "Jeans, shirts & chinos", "blue_jeans.png"], ["Kids", "Tees, frocks & dungarees", "kids_dungaree.png"]].map(([name, sub, img]) => (
          <button key={name} type="button" onClick={() => { setTab(name); document.getElementById("catalog")?.scrollIntoView({ behavior: "smooth" }); }}
            className="group flex items-center gap-4 p-3 rounded-xl bg-light-surface-container-lowest border border-light-outline-variant hover:shadow-md text-left transition-shadow">
            <img src={`/media/products/${img}`} alt="" className="w-20 h-24 object-cover rounded-lg bg-light-surface-container" />
            <span><span className="block font-headline text-headline-sm group-hover:text-light-primary">{name}</span><span className="text-body-sm text-light-on-surface-variant">{sub}</span></span>
          </button>
        ))}
      </section>

      <section id="catalog" className="scroll-mt-28 flex flex-col gap-gutter-lg">
        <div className="flex flex-wrap items-end justify-between gap-gutter-md">
          <div>
            <h2 className="font-headline text-headline-lg text-light-on-surface">Catalog</h2>
            <p className="text-body-md text-light-on-surface-variant">{q ? <>Results for “{q}” · </> : null}{items ? `${items.length} item${items.length === 1 ? "" : "s"}` : "Loading…"}</p>
          </div>
          <div className="flex flex-wrap gap-1 p-1 rounded-full bg-light-surface-container" role="tablist" aria-label="Category">
            {TABS.map((t) => (
              <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
                className={`px-4 py-1.5 rounded-full text-label-lg transition-colors duration-state-change ${tab === t ? "bg-light-primary text-light-on-primary" : "text-light-on-surface-variant hover:bg-light-surface-container-high"}`}>{t}</button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-gutter-sm items-center" aria-label="Filters">
          <select aria-label="Size" value={size} onChange={(e) => setSize(e.target.value)} className={select}><option value="">Any Size</option>{config.sizes.map((s) => <option key={s}>{s}</option>)}</select>
          <select aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)} className={select}><option value="">Any Colour</option>{allColours.map((c) => <option key={c}>{c}</option>)}</select>
          <select aria-label="Price" value={price} onChange={(e) => setPrice(e.target.value)} className={select}>{config.prices.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}</select>
          {(q || tab !== "All" || size || colour || price !== "all") && <button type="button" onClick={reset} className="px-3 py-2 text-label-lg text-light-secondary hover:underline">Clear filters</button>}
        </div>

        {error && <p className="p-4 rounded-lg bg-light-error-container text-light-on-error-container">{error}</p>}
        {items && items.length === 0 && !error && (
          <div className="p-gutter-xl rounded-xl bg-light-surface-container-low text-center">
            <p className="font-headline text-headline-sm">No items match these filters.</p>
            <p className="text-body-md text-light-on-surface-variant pb-3">Try clearing a filter, or ask our Style Concierge for ideas.</p>
            <button type="button" onClick={reset} className="px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg">Show everything</button>
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-gutter-lg">
          {(items || []).map((p) => <ProductCard key={p.id} product={p} />)}
        </div>
      </section>

      <section className="rounded-xl bg-light-primary text-light-on-primary p-gutter-xl grid md:grid-cols-2 gap-gutter-lg items-center">
        <div>
          <h2 className="font-headline text-headline-md">Visit HS Clothes Store, Chennai</h2>
          <p className="text-light-on-primary-container pt-2">42 Usman Road, T. Nagar, Chennai, Tamil Nadu 600017<br />Open 10 AM – 8 PM IST, every day · Shipping from Chennai across India</p>
        </div>
        <div className="flex flex-wrap gap-3 md:justify-end">
          <Link to="/size-finder" className="px-5 py-2.5 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-lg">Find my size</Link>
          <Link to="/returns" className="px-5 py-2.5 rounded-full border border-light-on-primary-container text-label-lg">Returns &amp; FAQs</Link>
        </div>
      </section>
    </div>
  );
}
