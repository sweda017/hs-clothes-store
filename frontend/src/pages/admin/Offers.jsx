import { useCallback, useEffect, useState } from "react";
import { adminApi, adminError } from "../../api/adminApi";
import { Badge, Btn, Card, Empty, Field, Page, inputCls, useAdmin } from "../../components/admin/ui";

export default function Offers() {
  const { say } = useAdmin();
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ code: "", name: "", percent: "" });
  const load = useCallback(() => adminApi.campaigns().then((d) => setRows(d.results)), []);
  useEffect(() => { load(); }, [load]);
  const run = (p, ok) => p.then(() => { say(ok); load(); }).catch((e) => say(adminError(e), "error"));
  return (
    <Page title="Coupons & promo details" subtitle="Create discount campaigns. The chatbot reports which offers sell best.">
      <div className="grid lg:grid-cols-12 gap-6 items-start">
      <Card className="!p-0 overflow-hidden lg:col-span-7"><div className="overflow-x-auto">
        <table className="w-full text-left text-body-md">
          <thead className="bg-light-surface-container text-label-md text-light-on-surface-variant"><tr>{["Code", "Campaign", "Discount", "Orders", "Status", ""].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-outline-variant">
            {rows.map((c) => (
              <tr key={c.id}><td className="px-4 py-3 font-mono text-mono-md font-bold text-light-primary">{c.code}</td><td className="px-4 py-3">{c.name}</td><td className="px-4 py-3">{c.percent}%</td><td className="px-4 py-3">{c.orders}</td>
                <td className="px-4 py-3"><Badge tone={c.active ? "in" : "out"}>{c.active ? "Active" : "Paused"}</Badge></td>
                <td className="px-4 py-3 text-right"><Btn kind="ghost" onClick={() => run(adminApi.toggleCampaign(c.id, !c.active), c.active ? "Offer paused" : "Offer active")}>{c.active ? "Pause" : "Activate"}</Btn></td></tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <Empty>No offers yet.</Empty>}
      </div></Card>
      <Card className="lg:col-span-5">
        <h2 className="font-headline text-headline-sm text-light-primary mb-3">Create new coupon</h2>
        <form onSubmit={(e) => { e.preventDefault(); run(adminApi.addCampaign(f).then(() => setF({ code: "", name: "", percent: "" })), "Offer saved"); }} className="grid sm:grid-cols-2 gap-gutter-md items-end">
          <Field label="Coupon code"><input required className={`${inputCls} uppercase`} value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} placeholder="FESTIVE20" /></Field>
          <Field label="Campaign name"><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Festive sale" /></Field>
          <Field label="Discount %"><input required type="number" min="1" max="90" className={inputCls} value={f.percent} onChange={(e) => setF({ ...f, percent: e.target.value })} /></Field>
          <button type="submit" className="px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg">Publish coupon</button>
        </form>
      </Card>
      </div>
    </Page>
  );
}
