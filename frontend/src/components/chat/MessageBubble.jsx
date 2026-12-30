import { richParts } from "../../utils/format";

export function Rich({ text }) {
  return richParts(text).map((p, i) =>
    p.type === "bold" ? <strong key={i}>{p.text}</strong>
    : p.type === "code" ? <span key={i} className="font-mono text-mono-md">{p.text}</span>
    : <span key={i}>{p.text}</span>
  );
}

export default function MessageBubble({ sender, message }) {
  if (sender === "user") {
    return (
      <div className="self-end max-w-[85%] rounded-xl rounded-br-sm bg-light-primary text-light-on-primary px-3.5 py-2 text-body-sm whitespace-pre-wrap break-words">
        {message}
      </div>
    );
  }
  if (!message) return null;
  return (
    <div className="rounded-xl rounded-bl-sm bg-light-surface-container-lowest border border-light-outline-variant px-3.5 py-2 text-body-sm text-light-on-surface whitespace-pre-wrap break-words">
      <Rich text={message} />
    </div>
  );
}
