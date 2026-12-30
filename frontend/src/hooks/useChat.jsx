import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, errorText } from "../api/chatApi";
import config from "../config/clothing.config";
import { useCart } from "../context/CartContext";

const ChatContext = createContext(null);
export const useChat = () => useContext(ChatContext);

let localId = 0;
const welcome = () => ({ id: `w${++localId}`, sender: "bot", message: config.welcome, cards: [], quick_replies: config.quickReplies });

export function ChatProvider({ children }) {
  const { setCart, refresh } = useCart();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [typing, setTyping] = useState(false);
  const [unread, setUnread] = useState(() => {
    try { return !localStorage.getItem("hs_chat_seen"); } catch { return true; }
  });
  const busy = useRef(false);

  // load saved conversation (session id lives in localStorage)
  useEffect(() => {
    api.history()
      .then((d) => {
        setMessages(d.messages.length ? d.messages : [welcome()]);
        if (d.cart) setCart(d.cart);
      })
      .catch(() => setMessages([welcome()]));
  }, [setCart]);

  const openChat = useCallback(() => {
    setOpen(true);
    setUnread(false);
    try { localStorage.setItem("hs_chat_seen", "1"); } catch { /* ignore */ }
  }, []);

  const botSays = useCallback((message, quick_replies = [], cards = []) => {
    setMessages((m) => [...m, { id: `l${++localId}`, sender: "bot", message, cards, quick_replies }]);
  }, []);

  const clearChat = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    try {
      await api.clearHistory();
      setMessages([welcome()]);
    } catch {
      botSays("I couldn't clear the chat right now. Please try again.", config.quickReplies);
    } finally {
      busy.current = false;
    }
  }, [botSays]);

  const send = useCallback(async (raw) => {
    const text = (raw || "").trim();
    if (!text || busy.current) return;
    busy.current = true;
    setMessages((m) => [...m.map((x) => ({ ...x, quick_replies: [] })), { id: `u${++localId}`, sender: "user", message: text, cards: [], quick_replies: [] }]);
    setTyping(true);
    try {
      const r = await api.chat(text);
      setMessages((m) => [...m, { id: `b${++localId}`, sender: "bot", message: r.reply, cards: r.cards || [], quick_replies: r.quick_replies || [] }]);
      if (r.cart) setCart(r.cart);
    } catch (e) {
      const msg = e?.response?.status === 429
        ? errorText(e)
        : "Sorry, I'm having trouble connecting right now. Please try again, or tap **Staff** and our team will help.";
      botSays(msg, config.quickReplies);
      refresh();
    } finally {
      setTyping(false);
      busy.current = false;
    }
  }, [botSays, refresh, setCart]);

  const value = useMemo(() => ({ open, setOpen, openChat, messages, typing, send, clearChat, botSays, unread }), [open, openChat, messages, typing, send, clearChat, botSays, unread]);
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}
