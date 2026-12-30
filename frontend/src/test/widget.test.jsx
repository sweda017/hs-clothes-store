import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/chatApi";
import ChatWidget from "../components/chat/ChatWidget";
import { CartProvider } from "../context/CartContext";
import { ChatProvider } from "../hooks/useChat";
import { inr, richParts } from "../utils/format";

const empty = { items: [], count: 0, total: 0 };

function setup() {
  vi.spyOn(api, "cart").mockResolvedValue(empty);
  vi.spyOn(api, "history").mockResolvedValue({ messages: [], cart: empty });
  return render(
    <MemoryRouter><CartProvider><ChatProvider><ChatWidget /></ChatProvider></CartProvider></MemoryRouter>
  );
}

describe("ChatWidget", () => {
  beforeEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

  it("shows only a round launcher icon until opened", () => {
    setup();
    expect(screen.getByRole("button", { name: /open ai style concierge/i })).toBeInTheDocument();
    expect(screen.queryByRole("log")).not.toBeInTheDocument();
  });

  it("opens, shows the welcome message and quick replies", async () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: /open ai style concierge/i }));
    expect(await screen.findByText(/Vanakkam/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Track my order/i })).toBeInTheDocument();
  });

  it("sends a message and renders the bot reply with a product card", async () => {
    setup();
    vi.spyOn(api, "chat").mockResolvedValue({
      reply: "Here is **1** match.", quick_replies: ["View my bag"], cart: empty,
      cards: [{ type: "products", items: [{ id: 1, name: "Black Casual Dress", price: 999, image: "/x.jpg", category: "Women", colour: "Black", variants: [{ id: 1, size: "M", stock: 3 }] }] }],
    });
    fireEvent.click(screen.getByRole("button", { name: /open ai style concierge/i }));
    await screen.findByText(/Vanakkam/);
    fireEvent.change(screen.getByLabelText(/type your message/i), { target: { value: "black dress" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));
    await waitFor(() => expect(screen.getByText("Black Casual Dress")).toBeInTheDocument());
    expect(screen.getByText("₹999")).toBeInTheDocument();
  });
});

describe("helpers", () => {
  it("formats rupees", () => expect(inr(1499)).toBe("₹1,499"));
  it("parses bold text safely", () => expect(richParts("a **b** <i>c</i>")[1]).toEqual({ type: "bold", text: "b" }));
});
