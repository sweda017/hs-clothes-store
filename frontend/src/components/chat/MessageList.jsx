import { useEffect, useRef } from "react";
import ChatProductCard from "./ChatProductCard";
import CartSummary from "./CartSummary";
import MessageBubble from "./MessageBubble";
import { HandoffCard, OrderTimeline, PolicyCard, ReturnCard, SizeCard } from "./InfoCards";

function Card({ card, onAction }) {
  switch (card.type) {
    case "products": return card.items.map((p) => <ChatProductCard key={p.id} product={p} />);
    case "cart": return <CartSummary cart={card.cart} onAction={onAction} />;
    case "order": return <OrderTimeline order={card.order} />;
    case "size": return <SizeCard card={card} onAction={onAction} />;
    case "policy": return <PolicyCard policy={card.policy} />;
    case "return": return <ReturnCard request={card.request} />;
    case "handoff": return <HandoffCard card={card} />;
    default: return null;
  }
}

export default function MessageList({ messages, typing, onAction }) {
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [messages, typing]);
  return (
    <div className="flex-1 min-h-0 overflow-y-auto p-3.5 flex flex-col gap-3 bg-light-surface" role="log" aria-live="polite">
      {messages.map((m) =>
        m.sender === "user" ? <MessageBubble key={m.id} sender="user" message={m.message} /> : (
          <div key={m.id} className="self-start max-w-[95%] w-full flex flex-col gap-2 items-start">
            <div className="max-w-full"><MessageBubble sender="bot" message={m.message} /></div>
            {(m.cards || []).map((c, i) => <div key={i} className="w-full"><Card card={c} onAction={onAction} /></div>)}
          </div>
        )
      )}
      {typing && (
        <div className="self-start rounded-xl rounded-bl-sm bg-light-surface-container-lowest border border-light-outline-variant px-3.5 py-2.5 flex gap-1" aria-label="Assistant is typing">
          {[0, 1, 2].map((i) => <span key={i} className="hs-dot w-1.5 h-1.5 rounded-full bg-light-on-surface-variant" style={{ animationDelay: `${i * 150}ms` }} />)}
        </div>
      )}
      <div ref={end} />
    </div>
  );
}
