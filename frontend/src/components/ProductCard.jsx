import { useState } from "react";
import { Link } from "react-router-dom";
import { useCart } from "../context/CartContext";
import { inr } from "../utils/format";

export default function ProductCard({ product: p }) {
  const { add } = useCart();
  const [size, setSize] = useState("");
  const [showSizes, setShowSizes] = useState(false);

  const addToBag = async () => {
    if (!size) { setShowSizes(true); return; }
    await add(p, size);
  };

  return (
    <article className="group flex flex-col rounded-xl overflow-hidden bg-light-surface-container-lowest border border-light-outline-variant hover:shadow-md transition-shadow duration-surface-enter">
      <Link to={`/product/${p.id}`} className="relative block aspect-[3/4] bg-light-surface-container overflow-hidden">
        <img src={p.image} alt={p.name} loading="lazy" className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-surface-enter" />
        <span className="absolute top-2 left-2 px-2.5 py-0.5 rounded-full bg-light-surface-container-lowest/90 text-label-sm text-light-primary">{p.category}</span>
        {p.badge && <span className="absolute top-2 right-2 px-2.5 py-0.5 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-sm">{p.badge}</span>}
        {!p.in_stock && <span className="absolute inset-0 bg-light-surface/70 inline-flex items-center justify-center text-label-lg">Sold out</span>}
      </Link>
      <div className="p-gutter-md flex flex-col gap-2 flex-1">
        <div className="flex items-start justify-between gap-2">
          <Link to={`/product/${p.id}`} className="font-headline text-headline-sm leading-snug hover:text-light-primary">{p.name}</Link>
          <span className="text-label-lg text-light-secondary tabular-nums shrink-0">{p.discount_percent > 0 && <s className="mr-1 text-light-on-surface-variant">{inr(p.mrp)}</s>}{inr(p.price)}{p.discount_percent > 0 && <span className="block text-label-sm">{p.discount_percent}% off</span>}</span>
        </div>
        <p className="flex items-center gap-1.5 text-body-sm text-light-on-surface-variant">
          <span className="w-3 h-3 rounded-full border border-light-outline-variant" style={{ background: p.colour_hex }} aria-hidden="true" />
          {p.colour} · {p.sub_category}
        </p>
        <p className="text-body-sm text-light-on-surface-variant line-clamp-2">{p.description}</p>
        {showSizes && (
          <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Choose a size">
            {p.variants.map((v) => (
              <button key={v.id} type="button" role="radio" aria-checked={size === v.size} disabled={v.stock === 0} onClick={() => setSize(v.size)}
                title={v.stock === 0 ? "Out of stock" : `${v.stock} left`}
                className={`min-w-9 px-2.5 py-1 rounded-full text-label-md border transition-colors duration-state-change ${v.stock === 0 ? "opacity-40 line-through border-light-outline-variant" : size === v.size ? "bg-light-primary text-light-on-primary border-light-primary" : "border-light-outline-variant hover:bg-light-surface-container"}`}>
                {v.size}
              </button>
            ))}
          </div>
        )}
        <div className="mt-auto pt-1 flex gap-2">
          <button type="button" onClick={() => setShowSizes((s) => !s)} className="flex-1 py-2 rounded-full border border-light-outline text-label-lg text-light-primary hover:bg-light-surface-container">View sizes</button>
          <button type="button" onClick={addToBag} disabled={!p.in_stock} className="flex-1 py-2 rounded-full bg-light-secondary text-light-on-secondary text-label-lg hover:opacity-90 disabled:opacity-40">
            {size ? `Add (${size})` : "Add"}
          </button>
        </div>
      </div>
    </article>
  );
}
