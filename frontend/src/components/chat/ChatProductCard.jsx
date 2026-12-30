import { Link } from "react-router-dom";
import { useCart } from "../../context/CartContext";
import { useChat } from "../../hooks/useChat";
import { inr } from "../../utils/format";

// Compact product card shown inside the chat window (size chips add to bag).
export default function ChatProductCard({ product: p }) {
  const { add } = useCart();
  const { botSays } = useChat();

  const pick = async (v) => {
    if (await add(p, v.size)) botSays(`Added **${p.name} (${v.size})** to your bag.`, ["View my bag", "Checkout", "Show popular picks"]);
  };

  return (
    <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-2.5 flex gap-2.5 items-start">
      <Link to={`/product/${p.id}`} className="shrink-0">
        <img src={p.image} alt={p.name} loading="lazy" className="w-14 h-[72px] object-cover rounded-md bg-light-surface-container" />
      </Link>
      <div className="flex-1 min-w-0 flex flex-col gap-1">
        <div className="flex items-start justify-between gap-2">
          <Link to={`/product/${p.id}`} className="text-label-md text-light-on-surface leading-tight hover:underline">{p.name}</Link>
          <span className="text-label-md text-light-secondary tabular-nums shrink-0">{inr(p.price)}</span>
        </div>
        <p className="text-body-sm text-light-on-surface-variant">{p.category} · {p.colour}</p>
        <div className="flex flex-wrap gap-1 pt-0.5">
          {p.variants.map((v) => (
            <button key={v.id} type="button" disabled={v.stock === 0} onClick={() => pick(v)}
              title={v.stock === 0 ? "Out of stock" : `${v.stock} left`}
              className={`px-2 py-0.5 rounded-full text-label-sm border ${v.stock === 0
                ? "opacity-50 line-through border-light-outline-variant"
                : "bg-light-surface-container-low border-light-outline-variant hover:bg-light-primary hover:text-light-on-primary transition-colors"}`}>
              {v.size}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
