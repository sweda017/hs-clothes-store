import { Link } from "react-router-dom";
import { useCart } from "../../context/CartContext";
import { inr } from "../../utils/format";

export function OrderTimeline({ order }) {
  const cancelled = order.status === "cancelled";
  return (
    <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 flex flex-col gap-2.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="font-mono text-mono-md text-light-primary">Order {order.reference_code}</span>
          <p className="text-body-sm text-light-on-surface-variant">{order.items.map((i) => `${i.name} (${i.size})`).join(", ")} · {inr(order.total)}</p>
        </div>
        <span className={`px-2.5 py-0.5 rounded-full text-label-sm shrink-0 ${cancelled ? "bg-light-error-container text-light-on-error-container" : "bg-light-secondary-container text-light-on-secondary-container"}`}>{order.status_label}</span>
      </div>
      {!cancelled && (
        <div className="grid grid-cols-4 gap-1 text-center">
          {order.steps.map((s) => (
            <div key={s.key} className="flex flex-col items-center gap-1">
              <span className={`w-6 h-6 rounded-full inline-flex items-center justify-center ${s.done ? (s.current ? "bg-light-secondary text-light-on-secondary" : "bg-light-primary text-light-on-primary") : "bg-light-surface-container text-light-on-surface-variant"}`}>
                <span className="material-symbols-outlined text-[14px]">{s.done ? (s.current && s.key === "shipped" ? "local_shipping" : "check") : "radio_button_unchecked"}</span>
              </span>
              <span className={`text-label-sm ${s.current ? "text-light-secondary" : s.done ? "" : "text-light-on-surface-variant"}`}>{s.label}</span>
            </div>
          ))}
        </div>
      )}
      {order.tracking_number && <p className="text-body-sm text-light-on-surface-variant">Tracking ID: <span className="font-mono text-light-on-surface">{order.tracking_number}</span></p>}
      <p className="text-body-sm text-light-on-surface-variant">{order.note}</p>
    </div>
  );
}

export function SizeCard({ card, onAction }) {
  const r = card.result;
  const { add } = useCart();
  const prod = card.product;
  return (
    <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 flex flex-col gap-2 text-center">
      <span className="text-label-md text-light-on-surface-variant">Best fit · {r.category} · {r.fit}</span>
      <p className="font-headline text-headline-md text-light-primary">Size {r.size}{r.alt_size ? ` / ${r.alt_size}` : ""}</p>
      <p className="text-body-sm text-light-on-surface-variant">{r.height_cm} cm · {r.weight_kg} kg</p>
      <div className="grid grid-cols-4 gap-1 text-body-sm tabular-nums">
        {[["Chest", r.chart_row.chest], ["Waist", r.chart_row.waist], ["Hip", r.chart_row.hip], ["Height", r.chart_row.height.replace(" cm", "")]].map(([l, v]) => (
          <div key={l} className="rounded bg-light-surface-container-low py-1"><div className="text-label-sm text-light-on-surface-variant">{l}</div>{v}</div>
        ))}
      </div>
      {prod && prod.units > 0 && (
        <button type="button" onClick={() => add({ id: prod.id, name: prod.name }, r.size) && onAction("View my bag")}
          className="py-1.5 rounded-full bg-light-primary text-light-on-primary text-label-md hover:bg-light-primary-container">Add {r.size} to bag ({prod.units} in stock)</button>
      )}
    </div>
  );
}

export const PolicyCard = ({ policy }) => (
  <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3">
    <p className="text-label-md mb-1">{policy.title}</p>
    <ul className="list-disc pl-4 text-body-sm text-light-on-surface-variant flex flex-col gap-1">{policy.points.map((p) => <li key={p}>{p}</li>)}</ul>
    <Link to="/returns" className="inline-block pt-2 text-label-md text-light-secondary hover:underline">Open Returns &amp; FAQs</Link>
  </div>
);

export const ReturnCard = ({ request: r }) => (
  <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 text-body-sm">
    <span className="font-mono text-mono-md text-light-primary">{r.reference_code}</span> · {r.type} for {r.item}
    <p className="text-light-on-surface-variant pt-1">Status: {r.status}. {r.message}</p>
  </div>
);

export const HandoffCard = ({ card }) => (
  <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-3 text-body-sm flex items-center gap-2">
    <span className="material-symbols-outlined text-light-primary">support_agent</span>
    <span>Handoff <span className="font-mono text-light-primary">{card.code}</span> created. Our team replies during store hours ({card.hours}).</span>
  </div>
);
