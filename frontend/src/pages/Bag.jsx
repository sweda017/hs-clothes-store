import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api/chatApi";
import { OrderTimeline } from "../components/chat/InfoCards";
import { useCart } from "../context/CartContext";
import { inr } from "../utils/format";

const input = "w-full rounded-lg bg-light-surface-container-lowest border-light-outline-variant text-body-md focus:border-light-primary focus:ring-light-primary";

function Timeline({ order }) {
  return (
    <div className="rounded-xl bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg flex flex-col gap-3">
      <OrderTimeline order={order} />
      <p className="text-body-sm text-light-on-surface-variant">Delivering to: {order.delivery_address}</p>
    </div>
  );
}

export default function Bag() {
  const { cart, setQuantity, remove, refresh } = useCart();
  const [form, setForm] = useState({ name: "", phone: "", email: "", address: "" });
  const [placing, setPlacing] = useState(false);
  const [err, setErr] = useState("");
  const [placed, setPlaced] = useState(null);
  const [trk, setTrk] = useState({ code: "", contact: "" });
  const [order, setOrder] = useState(null);
  const [trkErr, setTrkErr] = useState("");

  const place = async (e) => {
    e.preventDefault(); setErr(""); setPlacing(true);
    try {
      const o = await api.placeOrder(form);
      setPlaced(o); setTrk({ code: o.reference_code, contact: form.phone }); await refresh();
    } catch (er) { setErr(errorText(er)); } finally { setPlacing(false); }
  };
  const track = async (e) => {
    e.preventDefault(); setTrkErr(""); setOrder(null);
    try { setOrder(await api.trackOrder(trk.code, trk.contact)); } catch (er) { setTrkErr(errorText(er)); }
  };

  return (
    <div className="flex flex-col gap-section">
      <section className="grid lg:grid-cols-12 gap-gutter-xl">
        <div className="lg:col-span-7 flex flex-col gap-gutter-md">
          <h1 className="font-headline text-headline-lg">Shopping bag</h1>
          {placed && (
            <div className="p-gutter-lg rounded-xl bg-light-primary-container text-light-on-primary hs-pop" role="status">
              <p className="font-headline text-headline-md">🎉 Order placed!</p>
              <p>Your order code is <span className="font-mono text-mono-md bg-light-primary px-2 py-0.5 rounded">{placed.reference_code}</span> · {inr(placed.total)} · pay on delivery.</p>
              <p className="text-body-sm opacity-90">Keep this code with your phone number to track the order below.</p>
            </div>
          )}
          {cart.items.length === 0 ? (
            <div className="p-gutter-xl rounded-xl bg-light-surface-container-low text-center">
              <p className="font-headline text-headline-sm">Your bag is empty</p>
              <p className="text-body-md text-light-on-surface-variant pb-3">Add something you love — or ask the Style Concierge for ideas.</p>
              <Link to="/" className="px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg">Browse the catalog</Link>
            </div>
          ) : (
            <ul className="flex flex-col gap-gutter-md">
              {cart.items.map((i) => (
                <li key={i.id} className="flex gap-4 p-3 rounded-xl bg-light-surface-container-lowest border border-light-outline-variant">
                  <Link to={`/product/${i.product_id}`}><img src={i.image} alt={i.name} className="w-20 h-28 object-cover rounded-lg bg-light-surface-container" /></Link>
                  <div className="flex-1 flex flex-col gap-1">
                    <div className="flex justify-between gap-2"><Link to={`/product/${i.product_id}`} className="font-headline text-headline-sm hover:text-light-primary">{i.name}</Link><span className="text-label-lg tabular-nums">{inr(i.line_total)}</span></div>
                    <p className="text-body-sm text-light-on-surface-variant">Size {i.size} · {i.colour} · {inr(i.unit_price)} each</p>
                    <div className="mt-auto flex items-center justify-between">
                      <div className="inline-flex items-center rounded-full border border-light-outline-variant">
                        <button type="button" aria-label="Decrease quantity" onClick={() => setQuantity(i.id, i.quantity - 1)} className="w-8 h-8 hover:bg-light-surface-container rounded-full">−</button>
                        <span className="w-8 text-center tabular-nums" aria-live="polite">{i.quantity}</span>
                        <button type="button" aria-label="Increase quantity" onClick={() => setQuantity(i.id, i.quantity + 1)} disabled={i.quantity >= i.stock} className="w-8 h-8 hover:bg-light-surface-container rounded-full disabled:opacity-40">+</button>
                      </div>
                      <button type="button" onClick={() => remove(i.id)} className="text-label-md text-light-error hover:underline">Remove</button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <aside className="lg:col-span-5">
          <form onSubmit={place} className="sticky top-24 p-gutter-lg rounded-xl bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-gutter-md">
            <h2 className="font-headline text-headline-md">Order summary</h2>
            <div className="flex justify-between text-body-md"><span>Subtotal ({cart.count} items)</span><span className="tabular-nums">{inr(cart.total)}</span></div>
            <div className="flex justify-between text-body-md"><span>Shipping from Chennai</span><span className="text-success">Free</span></div>
            <div className="flex justify-between text-headline-sm font-headline border-t border-light-outline-variant pt-2"><span>Total</span><span className="tabular-nums">{inr(cart.total)}</span></div>
            <p className="text-body-sm text-light-on-surface-variant">Pay on delivery — no online payment needed.</p>
            <label className="text-label-md">Full name<input required className={input} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} autoComplete="name" /></label>
            <label className="text-label-md">Mobile number<input required inputMode="tel" className={input} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} autoComplete="tel" placeholder="98400 12345" /></label>
            <label className="text-label-md">Email (optional)<input type="email" className={input} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} autoComplete="email" /></label>
            <label className="text-label-md">Delivery address<textarea required rows={3} className={input} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="House no., street, area, Chennai 600001" /></label>
            {err && <p role="alert" className="p-3 rounded-lg bg-light-error-container text-light-on-error-container text-body-md">{err}</p>}
            <button disabled={placing || cart.items.length === 0} className="py-3 rounded-full bg-light-secondary text-light-on-secondary text-label-lg hover:opacity-90 disabled:opacity-40">{placing ? "Placing order…" : "Place order"}</button>
          </form>
        </aside>
      </section>

      <section id="track" className="scroll-mt-28 grid lg:grid-cols-2 gap-gutter-xl">
        <div>
          <h2 className="font-headline text-headline-lg">Track your order</h2>
          <p className="text-body-md text-light-on-surface-variant pb-gutter-md">For privacy we need your order code <em>and</em> the phone number or email used at checkout. Demo: <span className="font-mono">HS-8492</span> with <span className="font-mono">9876543210</span>.</p>
          <form onSubmit={track} className="flex flex-col gap-gutter-md p-gutter-lg rounded-xl bg-light-surface-container-low border border-light-outline-variant">
            <label className="text-label-md">Order code<input required className={`${input} font-mono`} value={trk.code} onChange={(e) => setTrk({ ...trk, code: e.target.value })} placeholder="HS-8492" /></label>
            <label className="text-label-md">Phone or email<input required className={input} value={trk.contact} onChange={(e) => setTrk({ ...trk, contact: e.target.value })} placeholder="98765 43210" /></label>
            <button className="py-2.5 rounded-full bg-light-primary text-light-on-primary text-label-lg hover:bg-light-primary-container">Track order</button>
            {trkErr && <p role="alert" className="p-3 rounded-lg bg-light-error-container text-light-on-error-container text-body-md">{trkErr}</p>}
          </form>
        </div>
        <div>{order ? <Timeline order={order} /> : <div className="h-full min-h-40 rounded-xl border border-dashed border-light-outline-variant inline-flex w-full items-center justify-center text-light-on-surface-variant p-gutter-lg text-center">Your order timeline will appear here.</div>}</div>
      </section>
    </div>
  );
}
