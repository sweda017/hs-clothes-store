import axios from "axios";
import { newSessionId } from "../utils/format";

const TOKEN_KEY = "hs_admin_token";
export const getToken = () => { try { return localStorage.getItem(TOKEN_KEY) || ""; } catch { return ""; } };
export const setToken = (t) => { try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ } };

const http = axios.create({ baseURL: "/api/clothing/admin", timeout: 30000 });
http.interceptors.request.use((c) => { const t = getToken(); if (t) c.headers.Authorization = `Bearer ${t}`; return c; });
http.interceptors.response.use((r) => r, (e) => {
  if (e.response?.status === 401 && !String(e.config?.url).includes("/login/")) { setToken(""); window.location.assign("/admin-panel/login"); }
  return Promise.reject(e);
});

function sessionId() {
  try {
    let id = localStorage.getItem("hs_admin_session");
    if (!id) { id = newSessionId(); localStorage.setItem("hs_admin_session", id); }
    return id;
  } catch { return (sessionId.fb ||= newSessionId()); }
}
const d = (r) => r.data;
const form = (obj) => { const f = new FormData(); Object.entries(obj).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") f.append(k, v); }); return f; };

export const adminApi = {
  login: (username, password) => http.post("/login/", { username, password }).then(d),
  download: (dataset, fmt) => http.get(`/export/${dataset}/${fmt}/`, { responseType: "blob" }).then(d),
  facts: () => http.get("/facts/").then(d),
  dashboard: () => http.get("/dashboard/").then(d),
  products: (q = "") => http.get("/products/", { params: { q } }).then(d),
  addProduct: (v) => http.post("/products/", form(v)).then(d),
  editProduct: (id, v) => http.patch(`/products/${id}/`, form(v)).then(d),
  setActive: (id, is_active) => http.patch(`/products/${id}/`, { is_active }).then(d),
  stocks: (params) => http.get("/stocks/", { params }).then(d),
  setStock: (id, body) => http.patch(`/variants/${id}/`, body).then(d),
  addVariant: (productId, body) => http.post(`/products/${productId}/variants/`, body).then(d),
  exportStock: () => http.get("/stocks/export/", { responseType: "blob" }).then(d),
  orders: (params) => http.get("/orders/", { params }).then(d),
  setOrder: (code, status) => http.patch(`/orders/${code}/`, { status }).then(d),
  returns: () => http.get("/returns/").then(d),
  setReturn: (code, status) => http.patch(`/returns/${code}/`, { status }).then(d),
  faqs: () => http.get("/faqs/").then(d),
  saveFaq: (v) => (v.id ? http.patch(`/faqs/${v.id}/`, v) : http.post("/faqs/", v)).then(d),
  deleteFaq: (id) => http.delete(`/faqs/${id}/`).then(d),
  handoffs: () => http.get("/handoffs/").then(d),
  resolveHandoff: (id) => http.patch(`/handoffs/${id}/`, {}).then(d),
  campaigns: () => http.get("/campaigns/").then(d),
  addCampaign: (v) => http.post("/campaigns/", v).then(d),
  toggleCampaign: (id, active) => http.patch(`/campaigns/${id}/`, { active }).then(d),
  chat: (message) => http.post("/chat/", { session_id: sessionId(), message }).then(d),
  chatHistory: () => http.get("/chat/history/", { params: { session_id: sessionId() } }).then(d),
  clearChat: () => http.delete("/chat/history/", { params: { session_id: sessionId() } }).then(d),
};

export const adminError = (e) => e?.response?.data?.error || "Something went wrong. Please try again.";
