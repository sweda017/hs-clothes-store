import { Bars } from "./ui";

// One card for every admin chatbot answer: numbers, a table and/or bars.
export default function ReportCard({ card }) {
  const { kpis = [], table, bars = [], note } = card;
  if (!kpis.length && !table && !bars.length && !note) return null;
  return (
    <div className="rounded-xl bg-light-surface-container-lowest border border-light-outline-variant p-3 flex flex-col gap-2.5 text-body-sm">
      {kpis.length > 0 && (
        <div className="grid grid-cols-2 gap-2">
          {kpis.map((k) => <div key={k.label} className="rounded-lg bg-light-surface-container-low px-2.5 py-1.5"><div className="text-label-sm text-light-on-surface-variant">{k.label}</div><div className="font-headline text-label-lg text-light-primary tabular-nums">{k.value}</div></div>)}
        </div>
      )}
      {table && (
        <div className="overflow-x-auto"><table className="w-full text-left">
          <thead><tr className="text-label-sm text-light-on-surface-variant border-b border-light-outline-variant">{table.columns.map((c, i) => <th key={i} className="py-1 pr-2 font-bold">{c}</th>)}</tr></thead>
          <tbody>{table.rows.map((r, i) => <tr key={i} className="border-b border-light-surface-container last:border-0">{r.map((c, j) => <td key={j} className={`py-1 pr-2 ${j === 0 ? "font-bold" : "tabular-nums"}`}>{c}</td>)}</tr>)}</tbody>
        </table></div>
      )}
      {bars.length > 0 && !table?.rows?.length && (
        <div className="flex flex-col gap-1">{(() => { const max = Math.max(1, ...bars.map((b) => b.value)); return bars.map((b) => (
          <div key={b.label} className="flex items-center gap-2"><span className="w-20 truncate">{b.label}</span><div className="flex-1 h-2 rounded-full bg-light-surface-container"><div className="h-full rounded-full bg-light-secondary" style={{ width: `${(b.value / max) * 100}%` }} /></div><span className="tabular-nums w-14 text-right">{b.value.toLocaleString("en-IN")}</span></div>)); })()}</div>
      )}
      {bars.length > 3 && table?.rows?.length > 0 && <Bars data={bars} height={56} />}
      {note && <p className="text-light-on-surface-variant">{note}</p>}
    </div>
  );
}
