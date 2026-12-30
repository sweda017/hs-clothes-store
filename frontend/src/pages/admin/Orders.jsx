import { useCallback, useEffect, useState } from "react";
import { adminApi, adminError } from "../../api/adminApi";
import { Badge, Btn, Card, Empty, Page, inputCls, useAdmin } from "../../components/admin/ui";
import { inr } from "../../utils/format";

const TABS = [["all", "All"], ["placed", "Pending"], ["packed", "Processing"], ["shipped", "Shipped"], ["delivered", "Delivered"], ["cancelled", "Cancelled"]];
const NEXT = { placed: [["packed", "Mark packed"]], packed: [["shipped", "Mark shipped"]], shipped: [["delivered", "Mark delivered"]] };
const TONE = { delivered: "in", cancelled: "out", placed: "low", packed: "low", shipped: "in" };

export default function Orders() {
  const { say } = useAdmin();
  const [rows, setRows] = useState([]);
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const [code, setCode] = useState("");
  const load = useCallback(() => adminApi.orders({ status, q }).then((d) => setRows(d.results)).catch(() => {}), [status, q]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  const move = async (o, to) => {
    if (to === "cancelled" && !window.confirm(`Cancel ${o.code}? Its items go back into stock.`)) return;
    try { await adminApi.setOrder(o.code, to); say(`${o.code} is now ${to}`); load(); } catch (e) { say(adminError(e), "error"); }
  };
  const sel = rows.find((o) => o.code === code) || rows[0];
  return (
    <Page title="Orders" subtitle="Move orders through packed → shipped → delivered. Shipping creates the tracking number customers see.">
      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" className="inline-flex flex-wrap gap-1 p-1 rounded-full bg-light-surface-container-low border border-light-outline-variant">
          {TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={status === k} onClick={() => setStatus(k)} className={`px-4 py-1.5 rounded-full text-label-md ${status === k ? "bg-light-primary text-light-on-primary" : "text-light-on-surface-variant"}`}>{l}</button>)}
        </div>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search code, name, phone…" aria-label="Search orders" className={`${inputCls} w-64 !rounded-full`} />
      </div>
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <Card className="lg:col-span-7 !p-0 overflow-x-auto">
          <table className="w-full text-left text-body-md">
            <thead className="bg-light-surface-container text-label-md text-light-on-surface-variant"><tr>{["Order", "Customer", "Total", "Status"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-outline-variant">
              {rows.map((o) => (
                <tr key={o.code} onClick={() => setCode(o.code)} className={`cursor-pointer ${sel?.code === o.code ? "bg-light-surface-container-low" : ""}`}>
                  <td className="px-4 py-3"><button type="button" aria-pressed={sel?.code === o.code} className="font-mono text-mono-md font-bold text-light-primary">{o.code}</button><div className="text-body-sm text-light-on-surface-variant">{o.placed}</div></td>
                  <td className="px-4 py-3">{o.customer}</td>
                  <td className="px-4 py-3 tabular-nums">{inr(o.total)}</td>
                  <td className="px-4 py-3"><Badge tone={TONE[o.status]}>{o.status_label}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {!rows.length && <Empty>No orders found.</Empty>}
        </Card>
        {sel && <Card className="lg:col-span-5 lg:sticky lg:top-24 flex flex-col gap-3">
          <div className="flex justify-between items-center"><h2 className="font-headline text-headline-sm text-light-primary">Order {sel.code}</h2><Badge tone={TONE[sel.status]}>{sel.status_label}</Badge></div>
          <p><strong>{sel.customer}</strong><br />{sel.phone}</p>
          <p className="text-body-sm text-light-on-surface-variant">{sel.placed} · {sel.payment}{sel.tracking && ` · ${sel.tracking}`}</p>
          <ul className="border-y border-light-outline-variant py-3 text-body-sm">{sel.items.map((i) => <li key={i}>{i}</li>)}</ul>
          <p className="flex justify-between"><span>Total</span><strong>{inr(sel.total)}</strong></p>
          <div className="flex flex-wrap gap-2">
            {(NEXT[sel.status] || []).map(([to, l]) => <Btn key={to} onClick={() => move(sel, to)}>{l}</Btn>)}
            {["placed", "packed"].includes(sel.status) && <Btn kind="danger" onClick={() => move(sel, "cancelled")}>Cancel order</Btn>}
          </div>
        </Card>}
      </div>
    </Page>
  );
}
