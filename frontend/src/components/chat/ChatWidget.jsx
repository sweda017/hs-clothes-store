import { useState } from "react";
import { Link } from "react-router-dom";
import config from "../../config/clothing.config";
import { useCart } from "../../context/CartContext";
import { useChat } from "../../hooks/useChat";
import { inr } from "../../utils/format";
import MessageList from "./MessageList";
import QuickReplies from "./QuickReplies";

export default function ChatWidget() {
  const { open, setOpen, openChat, messages, typing, send, clearChat, unread } = useChat();
  const { cart } = useCart();
  const [text, setText] = useState("");
  const last = [...messages].reverse().find((m) => m.sender === "bot");
  const quick = typing ? [] : last?.quick_replies || [];

  const submit = (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    send(text);
    setText("");
  };

  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3">
      {open && (
        <section aria-label={config.chatbotName}
          className="hs-pop w-[370px] max-w-[calc(100vw-2.5rem)] h-[min(600px,calc(100vh-7.5rem))] rounded-xl bg-light-surface-container-low border border-light-outline-variant shadow-xl overflow-hidden flex flex-col">
          <div className="px-4 py-3 bg-light-primary text-light-on-primary flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="w-8 h-8 rounded-full bg-light-secondary-container text-light-on-secondary-container inline-flex items-center justify-center">
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">smart_toy</span>
              </span>
              <div>
                <h2 className="font-headline text-label-lg leading-tight">{config.chatbotName}</h2>
                <p className="text-body-sm opacity-90">{config.chatbotSubtitle}</p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button type="button" onClick={clearChat} title="Clear chat history" disabled={typing} className="px-2.5 py-1 rounded-full bg-light-primary-container text-light-on-primary text-label-sm hover:opacity-90 disabled:opacity-50">Clear</button>
              <button type="button" onClick={() => send("Talk to staff")} title="Talk to Staff" disabled={typing} className="px-2.5 py-1 rounded-full bg-light-primary-container text-light-on-primary text-label-sm hover:opacity-90 disabled:opacity-50">Staff</button>
              <button type="button" onClick={() => setOpen(false)} aria-label="Minimize chat" className="w-8 h-8 rounded-full hover:bg-light-primary-container inline-flex items-center justify-center">
                <span className="material-symbols-outlined text-[18px]">expand_more</span>
              </button>
            </div>
          </div>

          <div className="px-4 py-2 bg-light-surface-container border-b border-light-outline-variant flex items-center justify-between text-body-sm">
            <span className="text-light-on-surface tabular-nums">Bag: {cart.count} {cart.count === 1 ? "item" : "items"} · {inr(cart.total)}</span>
            <button type="button" onClick={() => send("View my bag")} className="text-label-md text-light-secondary hover:underline">View in chat</button>
          </div>

          <MessageList messages={messages} typing={typing} onAction={send} />
          <QuickReplies items={quick} onPick={send} />

          <form onSubmit={submit} className="p-2.5 bg-light-surface-container-lowest border-t border-light-outline-variant flex items-center gap-2">
            <input value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="Type your message" placeholder={config.inputPlaceholder}
              className="flex-1 px-3.5 py-2 rounded-full bg-light-surface border border-light-outline-variant text-body-sm text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary" />
            <button type="submit" aria-label="Send message" disabled={typing}
              className="w-9 h-9 rounded-full bg-light-secondary text-light-on-secondary inline-flex items-center justify-center hover:opacity-90 shrink-0 disabled:opacity-50">
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">send</span>
            </button>
          </form>
        </section>
      )}

      {/* Floating launcher: a round icon in the bottom-right corner */}
      {!open && (
        <button type="button" onClick={openChat} aria-label={`Open ${config.chatbotName}`} title={config.chatbotName}
          className="relative w-14 h-14 rounded-full bg-light-primary text-light-on-primary shadow-lg hover:bg-light-primary-container transition-colors duration-state-change inline-flex items-center justify-center">
          <span className="material-symbols-outlined text-[28px]" aria-hidden="true">smart_toy</span>
          {unread && <span className="absolute top-0.5 right-0.5 w-3.5 h-3.5 rounded-full bg-light-secondary-container border-2 border-light-surface" />}
        </button>
      )}
    </div>
  );
}
