export const inr = (n) => `₹${Number(n || 0).toLocaleString("en-IN")}`;

// Split "**bold**" and `code` into React-safe pieces (no innerHTML).
export function richParts(text = "") {
  return String(text)
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
    .filter(Boolean)
    .map((part) => {
      if (part.startsWith("**")) return { type: "bold", text: part.slice(2, -2) };
      if (part.startsWith("`")) return { type: "code", text: part.slice(1, -1) };
      return { type: "text", text: part };
    });
}

export const newSessionId = () =>
  typeof crypto !== "undefined" && crypto.randomUUID
    ? crypto.randomUUID()
    : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
      });
