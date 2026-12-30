import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api/adminApi", async () => {
  const actual = await vi.importActual("../api/adminApi");
  return {
    ...actual,
    getToken: () => "tok",
    adminApi: {
      facts: async () => [{ order: "A", date: "2026-12-01", month: "2026-12", category: "Women", type: "Women Kurtas", product: "Kurta", size: "M", payment: "UPI", qty: 1, revenue: 212920, cost: 100 }],
      dashboard: async () => ({ revenue: 212920, profit: 85491, orders: 119, today_sales: 3000, month_sales: 40000, units_in_stock: 300, low_stock: 4, out_of_stock: 2, pending_orders: 5, open_returns: 1,
        daily: [{ day: "01 Dec", revenue: 100 }, { day: "02 Dec", revenue: 300 }], categories: [{ label: "Women", value: 500 }] }),
      products: async () => ({ categories: { Women: ["Dresses"] }, results: [{ id: 1, name: "Black Casual Dress", category: "Women", sub_category: "Dresses", brand: "HS", price: 999, cost_price: 0, colour: "Black", badge: "", description: "", is_active: true, image: "", total_stock: 26, variants: [{ id: 5, size: "M", colour: "Black", stock: 12, sku: "X" }] }] }),
      stocks: async () => ({ kpis: { skus: 2, units: 15, low: 1, out: 0 }, results: [{ id: 5, sku: "HS-W-BCD-M", product: "Black Casual Dress", category: "Women", size: "M", colour: "Black", price: 999, stock: 3, status: "low", hidden: false }] }),
      setStock: vi.fn(async () => ({ stock: 4 })),
      chatHistory: async () => ({ messages: [] }),
      chat: vi.fn(async () => ({ reply: "Total sales revenue is ₹2,12,920.", cards: [{ type: "report", kpis: [{ label: "Revenue", value: "₹2,12,920" }], table: { columns: ["Day", "Revenue"], rows: [["01 Dec", "₹100"]] }, bars: [], note: "" }], quick_replies: ["Show dashboard"] })),
    },
  };
});

import App from "../App";
import { api } from "../api/chatApi";
import { CartProvider } from "../context/CartContext";
import { ChatProvider } from "../hooks/useChat";

const empty = { items: [], count: 0, total: 0 };
const at = (path) => {
  vi.spyOn(api, "cart").mockResolvedValue(empty);
  vi.spyOn(api, "history").mockResolvedValue({ messages: [], cart: empty });
  vi.spyOn(api, "products").mockResolvedValue([]);
  return render(<MemoryRouter initialEntries={[path]}><CartProvider><ChatProvider><App /></ChatProvider></CartProvider></MemoryRouter>);
};
beforeEach(() => { window.HTMLElement.prototype.scrollIntoView = vi.fn(); window.scrollTo = vi.fn(); });

describe("admin block", () => {
  it("dashboard shows revenue, profit and stock health in the admin theme", async () => {
    const { container } = at("/admin-panel");
    expect((await screen.findAllByText("₹2,12,920"))[0]).toBeInTheDocument();
    expect(screen.getByText(/out of stock/)).toBeInTheDocument();
    expect(container.querySelector(".theme-admin")).not.toBeNull();
    expect(screen.getByLabelText("Open AI Admin Assistant")).toBeInTheDocument();
  });

  it("catalog lists products and opens the add-product form", async () => {
    at("/admin-panel/catalog");
    expect(await screen.findByText("Black Casual Dress")).toBeInTheDocument();
    expect(screen.getByText("not set")).toBeInTheDocument(); // missing cost price is flagged
    fireEvent.click(screen.getByText("Add product"));
    expect(await screen.findByText("Add a new product")).toBeInTheDocument();
  });

  it("stocks page adjusts stock", async () => {
    const { adminApi } = await import("../api/adminApi");
    at("/admin-panel/stocks");
    expect(await screen.findByText("HS-W-BCD-M")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Increase stock"));
    await waitFor(() => expect(adminApi.setStock).toHaveBeenCalledWith(5, { delta: 1 }));
  });

  it("admin chatbot answers with a report card", async () => {
    at("/admin-panel");
    fireEvent.click(await screen.findByLabelText("Open AI Admin Assistant"));
    fireEvent.change(screen.getByLabelText("Type your message"), { target: { value: "total revenue" } });
    fireEvent.click(screen.getByLabelText("Send message"));
    expect(await screen.findByText("Total sales revenue is ₹2,12,920.")).toBeInTheDocument();
    expect(await screen.findByText("₹100")).toBeInTheDocument();
  });

  it("the shop keeps its own colours and has no admin theme", async () => {
    const { container } = at("/returns");
    await waitFor(() => expect(container.querySelector("header")).not.toBeNull());
    expect(container.querySelector(".theme-admin")).toBeNull();
  });
});
