// Everything that is specific to this client (the "clothing" project) lives here.
export default {
  project: "clothing",
  storeName: "HS Clothes Store",
  city: "Chennai",
  chatbotName: "AI Style Concierge",
  chatbotSubtitle: "Online · Store, Sizing & Orders",
  welcome:
    "Vanakkam! 👋 I'm the AI Style Concierge of **HS Clothes Store, Chennai**. Ask me to find clothes, recommend your size, manage your bag, track an order or explain returns.",
  quickReplies: ["Black dress under ₹1,500", "Show men's jeans", "Recommend my size", "Track my order", "Return policy"],
  inputPlaceholder: "Ask about dress, size, HS-8492...",
  sizes: ["S", "M", "L", "XL", "30", "32", "34", "36", "4Y", "6Y", "8Y", "10Y"],
  prices: [
    { value: "all", label: "Any Price" },
    { value: "under1000", label: "Under ₹1,000", max: 999.99 },
    { value: "under1500", label: "Under ₹1,500", max: 1499.99 },
    { value: "1500plus", label: "₹1,500 & Above", min: 1500 },
  ],
};
