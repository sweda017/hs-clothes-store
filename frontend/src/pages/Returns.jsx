import { useEffect, useState } from "react";
import { api, errorText } from "../api/chatApi";
import { useChat } from "../hooks/useChat";

const input = "w-full rounded-lg bg-light-surface-container-lowest border-light-outline-variant text-body-md focus:border-light-primary focus:ring-light-primary";

export default function Returns() {
  const [policy, setPolicy] = useState(null);
  const [faqs, setFaqs] = useState([]);
  const [form, setForm] = useState({ reference_code: "", phone: "", request_type: "exchange", item: "", reason: "" });
  const [done, setDone] = useState(null);
  const [err, setErr] = useState("");
  const { openChat, botSays } = useChat();

  useEffect(() => { api.returnPolicy().then(setPolicy).catch(() => {}); api.faqs().then(setFaqs).catch(() => {}); }, []);

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setDone(null);
    try { setDone(await api.createReturn(form)); } catch (er) { setErr(errorText(er)); }
  };
  const staff = async () => {
    try {
      const h = await api.handoff("Customer asked for staff from the Returns & FAQs page");
      openChat();
      botSays(`I've asked our team to help you. Your handoff code is **${h.code}**. A stylist will reach out during store hours (${h.hours}).`, ["Return policy", "Track my order"], [{ type: "handoff", code: h.code, hours: h.hours }]);
    } catch (er) { setErr(errorText(er)); }
  };

  return (
    <div className="flex flex-col gap-section">
      <section>
        <h1 className="font-headline text-headline-lg">Returns, exchanges &amp; FAQs</h1>
        <p className="text-body-lg text-light-on-surface-variant max-w-2xl">Easy returns on every order. You can also ask the Style Concierge in the chat to raise a request for you.</p>
      </section>

      <section className="grid lg:grid-cols-2 gap-gutter-xl">
        <div className="p-gutter-lg rounded-xl bg-light-surface-container-low border border-light-outline-variant">
          <h2 className="font-headline text-headline-md pb-gutter-md">{policy?.title || "Return policy"}</h2>
          <ul className="flex flex-col gap-3">
            {(policy?.points || []).map((t) => <li key={t} className="flex gap-3 text-body-md"><span className="material-symbols-outlined text-light-primary" aria-hidden="true">check_circle</span>{t}</li>)}
          </ul>
        </div>

        <form onSubmit={submit} className="p-gutter-lg rounded-xl bg-light-surface-container-lowest border border-light-outline-variant flex flex-col gap-gutter-md">
          <h2 className="font-headline text-headline-md">Start a return or exchange</h2>
          <p className="text-body-sm text-light-on-surface-variant">Available once your order is delivered. Demo: <span className="font-mono">HS-7310</span> with <span className="font-mono">9876543210</span>.</p>
          <div className="grid sm:grid-cols-2 gap-gutter-md">
            <label className="text-label-md">Order code<input required className={`${input} font-mono`} value={form.reference_code} onChange={(e) => setForm({ ...form, reference_code: e.target.value })} placeholder="HS-7310" /></label>
            <label className="text-label-md">Phone or email<input required className={input} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
          </div>
          <div className="grid sm:grid-cols-2 gap-gutter-md">
            <label className="text-label-md">Request type<select className={input} value={form.request_type} onChange={(e) => setForm({ ...form, request_type: e.target.value })}><option value="exchange">Exchange (different size)</option><option value="return">Return (refund)</option></select></label>
            <label className="text-label-md">Item<input required className={input} value={form.item} onChange={(e) => setForm({ ...form, item: e.target.value })} placeholder="e.g. Crimson Linen Kurta" /></label>
          </div>
          <label className="text-label-md">Reason<textarea required rows={2} className={input} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="Need size L" /></label>
          {err && <p role="alert" className="p-3 rounded-lg bg-light-error-container text-light-on-error-container text-body-md">{err}</p>}
          {done && <p role="status" className="p-3 rounded-lg bg-light-primary-container text-light-on-primary text-body-md hs-pop">Request <span className="font-mono">{done.reference_code}</span> created for {done.item}. {done.message}</p>}
          <button className="py-2.5 rounded-full bg-light-secondary text-light-on-secondary text-label-lg hover:opacity-90">Submit request</button>
        </form>
      </section>

      <section className="grid lg:grid-cols-3 gap-gutter-xl">
        <div className="lg:col-span-2">
          <h2 className="font-headline text-headline-md pb-gutter-md">Frequently asked questions</h2>
          <div className="flex flex-col gap-2">
            {faqs.map((f) => (
              <details key={f.id} className="group rounded-xl bg-light-surface-container-lowest border border-light-outline-variant px-4 py-3">
                <summary className="cursor-pointer list-none flex items-center justify-between gap-3 text-label-lg">{f.question}<span className="material-symbols-outlined group-open:rotate-180 transition-transform" aria-hidden="true">expand_more</span></summary>
                <p className="pt-2 text-body-md text-light-on-surface-variant">{f.answer}</p>
              </details>
            ))}
          </div>
        </div>
        <aside className="p-gutter-lg rounded-xl bg-light-primary text-light-on-primary self-start">
          <span className="material-symbols-outlined text-[32px] text-light-secondary-container" aria-hidden="true">support_agent</span>
          <h2 className="font-headline text-headline-md">Still need help?</h2>
          <p className="text-light-on-primary-container pb-gutter-md">Chat with our Chennai team, 10 AM – 8 PM IST.</p>
          <button type="button" onClick={staff} className="px-5 py-2.5 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-lg">Talk to Staff</button>
        </aside>
      </section>
    </div>
  );
}
