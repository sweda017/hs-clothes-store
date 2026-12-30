import axios from "axios";
import { newSessionId } from "../utils/format";

const http = axios.create({ baseURL: "/api/clothing", timeout: 30000 });

export function getSessionId() {
  try {
    let id = localStorage.getItem("hs_session_id");
    if (!id) {
      id = newSessionId();
      localStorage.setItem("hs_session_id", id);
    }
    return id;
  } catch {
    return (getSessionId.fallback ||= newSessionId());
  }
}

export const errorText = (e, fallback = "Something went wrong. Please try again.") =>
  e?.response?.data?.error || (e?.code === "ECONNABORTED" ? "The request timed out." : fallback);

const sid = () => getSessionId();

export const api = {
  // chatbot
  chat: (message) => http.post("/chat/", { session_id: sid(), message }).then((r) => r.data),
  history: () => http.get("/chat/history/", { params: { session_id: sid() } }).then((r) => r.data),
  clearHistory: () => http.delete("/chat/history/", { params: { session_id: sid() } }).then((r) => r.data),
  handoff: (reason) => http.post("/handoff/", { session_id: sid(), reason }).then((r) => r.data),
  // catalogue
  info: () => http.get("/info/").then((r) => r.data),
  products: (params) => http.get("/products/", { params }).then((r) => r.data.results),
  product: (id) => http.get(`/products/${id}/`).then((r) => r.data),
  recommendations: (productId) => http.get("/products/recommendations/", { params: { product_id: productId } }).then((r) => r.data.results),
  sizeRecommendation: (body) => http.post("/size-recommendation/", body).then((r) => r.data),
  // cart & orders
  cart: () => http.get("/cart/", { params: { session_id: sid() } }).then((r) => r.data),
  addToCart: (body) => http.post("/cart/items/", { session_id: sid(), ...body }).then((r) => r.data),
  setQuantity: (id, quantity) => http.patch(`/cart/items/${id}/`, { session_id: sid(), quantity }).then((r) => r.data),
  removeItem: (id) => http.delete(`/cart/items/${id}/`, { params: { session_id: sid() } }).then((r) => r.data),
  placeOrder: (body) => http.post("/orders/", { session_id: sid(), ...body }).then((r) => r.data),
  trackOrder: (code, contact) =>
    http.get(`/orders/${encodeURIComponent(code.trim())}/`, { params: contact.includes("@") ? { email: contact.trim() } : { phone: contact.trim() } }).then((r) => r.data),
  // returns & faqs
  returnPolicy: () => http.get("/policies/returns/").then((r) => r.data),
  createReturn: (body) => http.post("/returns/", body).then((r) => r.data),
  faqs: () => http.get("/faqs/").then((r) => r.data),
};
