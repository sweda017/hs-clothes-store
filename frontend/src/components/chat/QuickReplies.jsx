export default function QuickReplies({ items = [], onPick }) {
  if (!items.length) return null;
  return (
    <div className="px-3.5 py-2 border-t border-light-outline-variant bg-light-surface-container-lowest flex items-center gap-1.5 overflow-x-auto" aria-label="Suggested replies">
      {items.map((r) => (
        <button key={r} type="button" onClick={() => onPick(r)}
          className="shrink-0 px-3 py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant text-label-sm text-light-on-surface hover:bg-light-surface-container transition-colors duration-state-change">
          {r}
        </button>
      ))}
    </div>
  );
}
