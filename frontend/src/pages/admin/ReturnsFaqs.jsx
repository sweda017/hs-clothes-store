import { useCallback, useEffect, useState } from "react";
import { adminApi, adminError } from "../../api/adminApi";
import { Badge, Btn, Card, Empty, Field, Page, inputCls, useAdmin } from "../../components/admin/ui";
import { inr } from "../../utils/format";

const TONE = { requested: "low", approved: "in", completed: "in", rejected: "out" };

export default function ReturnsFaqs() {
  const { say } = useAdmin();
  const [returns, setReturns] = useState([]);
  const [faqs, setFaqs] = useState([]);
  const [handoffs, setHandoffs] = useState([]);
  const [faq, setFaq] = useState({ question: "", answer: "" });
  const load = useCallback(() => {
    adminApi.returns().then((d) => setReturns(d.results)); adminApi.faqs().then((d) => setFaqs(d.results)); adminApi.handoffs().then((d) => setHandoffs(d.results));
  }, []);
  useEffect(load, [load]);
  const run = (p, ok) => p.then(() => { say(ok); load(); }).catch((e) => say(adminError(e), "error"));
  return (
    <Page title="Returns, Exchanges & FAQs" subtitle="Review 14-day return / exchange requests, edit the FAQs the chatbot uses, and answer staff handoff requests.">
      <section className="grid lg:grid-cols-2 gap-gutter-lg items-start">
        <Card className="flex flex-col gap-3 bg-light-surface-container-low">
          <h2 className="font-headline text-headline-sm">Return & exchange requests</h2>
          {returns.map((r) => (
            <div key={r.code} className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-4 flex flex-col gap-2">
              <div className="flex justify-between items-center gap-2"><span className="font-mono text-mono-md font-bold text-light-primary">{r.code} · {r.order}</span><Badge tone={TONE[r.status]}>{r.status_label}</Badge></div>
              <p className="text-body-md">{r.item} ({r.size}) · <span className="capitalize">{r.type}</span> · {inr(r.amount)}</p>
              <p className="text-body-sm text-light-on-surface-variant">“{r.reason}” · {r.date}</p>
              <div className="flex gap-2 flex-wrap">
                {r.status === "requested" && <Btn onClick={() => run(adminApi.setReturn(r.code, "approved"), `${r.code} approved`)}>Approve</Btn>}
                {r.status === "approved" && <Btn onClick={() => run(adminApi.setReturn(r.code, "completed"), `${r.code} completed`)}>Mark completed</Btn>}
                {["requested", "approved"].includes(r.status) && <Btn kind="danger" onClick={() => run(adminApi.setReturn(r.code, "rejected"), `${r.code} rejected`)}>Reject</Btn>}
              </div>
            </div>
          ))}
          {!returns.length && <Empty>No return requests.</Empty>}
        </Card>
        <div className="flex flex-col gap-gutter-lg">
          <Card className="flex flex-col gap-3">
            <h2 className="font-headline text-headline-sm">Store FAQs (used by the chatbot)</h2>
            {faqs.map((f) => (
              <details key={f.id} className="border-b border-light-outline-variant pb-2">
                <summary className="cursor-pointer text-body-md font-bold">{f.question}</summary>
                <p className="text-body-sm text-light-on-surface-variant py-1.5">{f.answer}</p>
                <Btn kind="danger" className="!py-1" onClick={() => window.confirm("Delete this FAQ?") && run(adminApi.deleteFaq(f.id), "FAQ deleted")}>Delete</Btn>
              </details>
            ))}
            <form onSubmit={(e) => { e.preventDefault(); run(adminApi.saveFaq(faq).then(() => setFaq({ question: "", answer: "" })), "FAQ added"); }} className="flex flex-col gap-2 pt-2">
              <Field label="New question"><input required className={inputCls} value={faq.question} onChange={(e) => setFaq({ ...faq, question: e.target.value })} /></Field>
              <Field label="Answer"><textarea required rows={2} className={inputCls} value={faq.answer} onChange={(e) => setFaq({ ...faq, answer: e.target.value })} /></Field>
              <button type="submit" className="self-start px-5 py-2 rounded-full bg-light-primary text-light-on-primary text-label-lg">Add FAQ</button>
            </form>
          </Card>
          <Card className="flex flex-col gap-3">
            <h2 className="font-headline text-headline-sm">Staff handoff requests</h2>
            {handoffs.map((h) => (
              <div key={h.id} className="flex items-center justify-between gap-2 border-b border-light-outline-variant pb-2 text-body-md">
                <div><span className="font-mono text-mono-md font-bold text-light-primary">{h.code}</span> · {h.reason}<div className="text-body-sm text-light-on-surface-variant">{h.date}</div></div>
                {h.status === "open" ? <Btn kind="ghost" onClick={() => run(adminApi.resolveHandoff(h.id), "Marked resolved")}>Resolve</Btn> : <Badge>Resolved</Badge>}
              </div>
            ))}
            {!handoffs.length && <Empty>No handoff requests.</Empty>}
          </Card>
        </div>
      </section>
    </Page>
  );
}
