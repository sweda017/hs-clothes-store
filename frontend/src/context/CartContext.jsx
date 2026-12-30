import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api/chatApi";
import { inr } from "../utils/format";

const CartContext = createContext(null);
export const useCart = () => useContext(CartContext);

export function CartProvider({ children }) {
  const [cart, setCart] = useState({ items: [], count: 0, total: 0 });
  const [toast, setToast] = useState(null);

  const notify = useCallback((message, kind = "ok") => {
    setToast({ message, kind, id: Date.now() });
  }, []);
  useEffect(() => {
    if (!toast) return undefined;
    const t = setTimeout(() => setToast(null), 3200);
    return () => clearTimeout(t);
  }, [toast]);

  const refresh = useCallback(() => api.cart().then(setCart).catch(() => {}), []);
  useEffect(() => { refresh(); }, [refresh]);

  const add = useCallback(async (product, size) => {
    try {
      const body = { product_id: product.id, size };
      const next = await api.addToCart(body);
      setCart(next);
      notify(`Added ${product.name} (${size}) to your bag · ${inr(next.total)}`);
      return true;
    } catch (e) {
      notify(errorText(e), "error");
      return false;
    }
  }, [notify]);

  const setQuantity = useCallback(async (id, q) => {
    try { setCart(await api.setQuantity(id, q)); } catch (e) { notify(errorText(e), "error"); }
  }, [notify]);
  const remove = useCallback(async (id) => {
    try { setCart(await api.removeItem(id)); } catch (e) { notify(errorText(e), "error"); }
  }, [notify]);

  const value = useMemo(() => ({ cart, setCart, refresh, add, setQuantity, remove, toast, notify }), [cart, refresh, add, setQuantity, remove, toast, notify]);
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}
