import { useCallback, useEffect, useRef, useState } from "react";
import { adminApi } from "../../api/adminApi";
import MessageBubble from "../chat/MessageBubble";
import QuickReplies from "../chat/QuickReplies";
import DownloadCard from "./DownloadCard";
import ReportCard from "./ReportCard";

const WELCOME = {
  id: "w0", sender: "bot", cards: [],
  message: "Vanakkam! 👋 I'm your **Admin Assistant**. Ask any question about sales, products, stock, customers, orders, profit, returns, offers or feedback, or tell me what to do: add a product, change stock or price, update an order.",
  quick_replies: ["Show dashboard", "Download stocks", "Today's sales", "Which products have low stock?", "Give me a complete business performance summary.", "Add product", "Browse all questions"],
};
let n = 0;

export default function AdminChatWidget() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([WELCOME]);
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState("");
  const [attachment, setAttachment] = useState(null);
  const fileInput = useRef(null);
  const busy = useRef(false);
  const end = useRef(null);

  useEffect(() => { adminApi.chatHistory().then((d) => d.messages.length && setMessages(d.messages)).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [messages, typing, open]);

  const send = useCallback(async (raw) => {
    const typed = (raw || "").trim();
    const t = attachment ? `${typed || "Please analyse this attached file for HS Clothes Store."}\\n\\nATTACHED FILE: ${attachment.name}\\n${attachment.content}` : typed;
    if (!t || busy.current) return;
    if (t.length > 20000) {
      setMessages((m) => [...m, { id: `e${++n}`, sender: "bot", message: "That attachment is too large. Please use a text/CSV file under about 18 KB.", cards: [], quick_replies: [] }]);
      return;
    }
    busy.current = true;
    setMessages((m) => [...m.map((x) => ({ ...x, quick_replies: [] })), { id: `u${++n}`, sender: "user", message: t, cards: [], quick_replies: [] }]);
    setTyping(true);
    setAttachment(null);
    if (fileInput.current) fileInput.current.value = "";
    try {
      const r = await adminApi.chat(t);
      window.dispatchEvent(new Event("hs-data-changed"));
      setMessages((m) => [...m, { id: `b${++n}`, sender: "bot", message: r.reply, cards: r.cards || [], quick_replies: r.quick_replies || [] }]);
    } catch (e) {
      setMessages((m) => [...m, { id: `e${++n}`, sender: "bot", message: e?.response?.data?.error || "Sorry, I couldn't reach the server. Please try again.", cards: [], quick_replies: WELCOME.quick_replies }]);
    } finally { setTyping(false); busy.current = false; }
  }, []);

  const clear = async () => { try { await adminApi.clearChat(); } catch { /* ignore */ } setMessages([WELCOME]); };
  const submit = (e) => { e.preventDefault(); send(text); setText(""); };
  const chooseFile = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 18000) {
      setMessages((m) => [...m, { id: `e${++n}`, sender: "bot", message: "Please choose a text, CSV, JSON or Markdown file smaller than 18 KB.", cards: [], quick_replies: [] }]);
      e.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setAttachment({ name: file.name, content: String(reader.result || "") });
    reader.onerror = () => setMessages((m) => [...m, { id: `e${++n}`, sender: "bot", message: "I couldn't read that file. Please try another text-based file.", cards: [], quick_replies: [] }]);
    reader.readAsText(file);
  };
  const last = [...messages].reverse().find((m) => m.sender === "bot");

  useEffect(() => { const show = () => setOpen(true); window.addEventListener("hs-open-chat", show); return () => window.removeEventListener("hs-open-chat", show); }, []);
  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3">
      {open && (
        <section aria-label="AI Admin Assistant" className="hs-pop w-[420px] max-w-[calc(100vw-2.5rem)] h-[min(640px,calc(100vh-7.5rem))] rounded-xl bg-light-surface-container-low border border-light-outline-variant shadow-xl overflow-hidden flex flex-col">
          <div className="px-4 py-3 bg-light-primary text-light-on-primary flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="w-8 h-8 rounded-full bg-light-secondary-container text-light-on-secondary-container inline-flex items-center justify-center"><span className="material-symbols-outlined text-[18px]" aria-hidden="true">smart_toy</span></span>
              <div><h2 className="font-headline text-label-lg leading-tight">AI Operations Copilot</h2><p className="text-body-sm opacity-90">Online · Sales, stock & store actions</p></div>
            </div>
            <div className="flex items-center gap-1">
              <button type="button" onClick={() => send("Browse all questions")} disabled={typing} className="px-2.5 py-1 rounded-full bg-light-primary-container text-label-sm hover:opacity-90 disabled:opacity-50">Questions</button>
              <button type="button" onClick={clear} disabled={typing} className="px-2.5 py-1 rounded-full bg-light-primary-container text-label-sm hover:opacity-90 disabled:opacity-50">Clear</button>
              <button type="button" onClick={() => setOpen(false)} aria-label="Minimize chat" className="w-8 h-8 rounded-full hover:bg-light-primary-container inline-flex items-center justify-center"><span className="material-symbols-outlined text-[18px]">expand_more</span></button>
            </div>
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto p-3.5 flex flex-col gap-3 bg-light-surface" role="log" aria-live="polite">
            {messages.map((m) => m.sender === "user" ? <MessageBubble key={m.id} sender="user" message={m.message} /> : (
              <div key={m.id} className="self-start max-w-[96%] w-full flex flex-col gap-2 items-start">
                <div className="max-w-full"><MessageBubble sender="bot" message={m.message} /></div>
                {(m.cards || []).map((c, i) => <div key={i} className="w-full">{c.type === "download" ? <DownloadCard files={c.files} /> : <ReportCard card={c} />}</div>)}
              </div>
            ))}
            {typing && <div className="self-start rounded-xl bg-light-surface-container-lowest border border-light-outline-variant px-3.5 py-2.5 flex gap-1" aria-label="Assistant is typing">{[0, 1, 2].map((i) => <span key={i} className="hs-dot w-1.5 h-1.5 rounded-full bg-light-on-surface-variant" style={{ animationDelay: `${i * 150}ms` }} />)}</div>}
            <div ref={end} />
          </div>
          <QuickReplies items={typing ? [] : last?.quick_replies || []} onPick={send} />
          {attachment && <div className="px-3 pt-2 flex items-center gap-2 text-xs text-light-on-surface-variant"><span className="material-symbols-outlined text-base">attach_file</span><span className="truncate">{attachment.name}</span><button type="button" onClick={() => setAttachment(null)} className="underline">Remove</button></div>}
          <form onSubmit={submit} className="p-2.5 bg-light-surface-container-lowest border-t border-light-outline-variant flex items-center gap-2">
            <input ref={fileInput} type="file" accept=".txt,.csv,.json,.md,.log,text/plain,text/csv,application/json" onChange={chooseFile} className="hidden" aria-label="Choose a file to attach" />
            <button type="button" onClick={() => fileInput.current?.click()} disabled={typing} title="Attach a text, CSV, JSON or Markdown file" aria-label="Attach file" className="h-9 px-2.5 rounded-full border border-light-outline-variant text-light-primary inline-flex items-center justify-center gap-1.5 hover:bg-light-surface shrink-0 disabled:opacity-50"><span className="material-symbols-outlined text-[17px]">attach_file</span><span className="text-xs font-semibold">Files</span></button>
            <input value={text} onChange={(e) => setText(e.target.value)} maxLength={20000} aria-label="Type your message" placeholder="Ask about sales, stock, profit… or add a product"
              className="flex-1 min-w-0 px-3.5 py-2 rounded-full bg-light-surface border border-light-outline-variant text-body-sm text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary" />
            <button type="submit" aria-label="Send message" disabled={typing} className="w-9 h-9 rounded-full bg-light-secondary text-light-on-secondary inline-flex items-center justify-center hover:opacity-90 shrink-0 disabled:opacity-50"><span className="material-symbols-outlined text-[18px]" aria-hidden="true">send</span></button>
          </form>
        </section>
      )}
      {!open && (
        <button type="button" onClick={() => setOpen(true)} aria-label="Open AI Admin Assistant" title="AI Admin Assistant" className="w-14 h-14 rounded-full bg-light-primary text-light-on-primary shadow-lg hover:bg-light-primary-container transition-colors duration-state-change inline-flex items-center justify-center">
          <span className="material-symbols-outlined text-[28px]" aria-hidden="true">smart_toy</span>
        </button>
      )}
    </div>
  );
}
