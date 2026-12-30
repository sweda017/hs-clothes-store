import { Link } from "react-router-dom";
import { inr } from "../../utils/format";

export default function CartSummary({ cart, onAction }) {
  if (!cart.items.length) {
    return <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 text-body-sm text-light-on-surface-variant">Your bag is empty.</div>;
  }
  return (
    <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 flex flex-col gap-2">
      {cart.items.map((i) => (
        <div key={i.id} className="flex items-center gap-2.5">
          <img src={i.image} alt="" className="w-9 h-12 object-cover rounded bg-light-surface-container" />
          <div className="flex-1 min-w-0">
            <p className="text-label-md truncate">{i.name}</p>
            <p className="text-body-sm text-light-on-surface-variant">Size {i.size} · Qty {i.quantity}</p>
          </div>
          <span className="text-label-md tabular-nums">{inr(i.line_total)}</span>
        </div>
      ))}
      <div className="flex justify-between border-t border-light-outline-variant pt-2 text-label-lg">
        <span>Total</span><span className="tabular-nums">{inr(cart.total)}</span>
      </div>
      <div className="flex gap-2">
        <button type="button" onClick={() => onAction("Checkout")} className="flex-1 py-1.5 rounded-full bg-light-primary text-light-on-primary text-label-md hover:bg-light-primary-container">Checkout</button>
        <Link to="/bag" className="px-3 py-1.5 rounded-full border border-light-outline-variant text-label-md text-light-primary hover:bg-light-surface-container">Open bag</Link>
      </div>
    </div>
  );
}
