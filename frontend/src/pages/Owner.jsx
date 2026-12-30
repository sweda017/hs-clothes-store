import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import "./owner.css";

async function call(path, body) {
  const token = document.cookie.match(/csrftoken=([^;]+)/)?.[1];
  const res = await fetch(`/api/owner/${path}/`, body && { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": token }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

const FORMS = {
  product: ["Add product", "name category brand price cost size colour stock sku"],
  order: ["Record order", "sku qty phone name city age payment coupon campaign discount"],
  return: ["Record return", "order reason refund"],
  review: ["Record review", "product rating comment"],
};
const ASK = ["Dashboard", "Today's sales", "Low stock products", "Top 5 best-selling products", "Pending orders", "Total profit", "Return rate"];

function Form({ type, onSaved }) {
  const [title, fields] = FORMS[type];
  const [note, setNote] = useState("");
  async function save(e) {
    e.preventDefault();
    const form = e.target;
    try { onSaved(await call(type, Object.fromEntries(new FormData(form)))); form.reset(); setNote("Saved"); }
    catch (err) { setNote(err.message); }
  }
  return (
    <details open={type === "product"}>
      <summary>{title}</summary>
      <form onSubmit={save}>
        {fields.split(" ").map((f) => <input key={f} name={f} placeholder={f} aria-label={f} required={["name", "category", "brand", "price", "cost", "size", "colour", "stock", "sku", "qty", "phone", "order", "reason", "product", "rating"].includes(f) && !(type === "product" && f === "sku")} />)}
        <button>{title}</button> <span role="status">{note}</span>
      </form>
    </details>
  );
}

export default function Owner() {
  const [owner, setOwner] = useState(false);
  const [error, setError] = useState("");
  const [stock, setStock] = useState([]);
  const [find, setFind] = useState("");
  const [log, setLog] = useState([{ bot: true, text: "Ask about sales, stock, orders or customers, or give a command such as: add stock SKU 10" }]);
  const [text, setText] = useState("");
  const load = () => call("stock").then((d) => setStock(d.stock));

  useEffect(() => { call("session").then((d) => setOwner(d.owner)).catch(() => {}); }, []);
  useEffect(() => { if (owner) load(); }, [owner]);

  async function signIn(e) {
    e.preventDefault();
    try { setOwner((await call("session", Object.fromEntries(new FormData(e.target)))).owner); }
    catch (err) { setError(err.message); }
  }
  async function send(message) {
    if (!message.trim()) return;
    setText("");
    setLog((l) => [...l, { text: message }]);
    let reply;
    try { reply = (await call("chat", { message })).reply; load(); } catch (err) { reply = err.message; }
    setLog((l) => [...l, { bot: true, text: reply }]);
  }

  if (!owner) return (
    <main className="owner login">
      <form onSubmit={signIn}>
        <h1>Owner login</h1>
        <input name="username" placeholder="Username" aria-label="Username" />
        <input name="password" type="password" placeholder="Password" aria-label="Password" />
        <button>Log in</button>
        <p role="alert">{error}</p>
        <Link to="/">Back to store</Link>
      </form>
    </main>
  );

  return (
    <main className="owner">
      <header><h1>HS owner desk</h1><Link to="/">View store</Link><button onClick={() => call("session", { logout: true }).then(() => setOwner(false))}>Log out</button></header>
      <div className="cols">
        <section>
          {Object.keys(FORMS).map((k) => <Form key={k} type={k} onSaved={(d) => setStock(d.stock)} />)}
          <h2>Stock list</h2>
          <input placeholder="Search name or SKU" aria-label="Search stock" value={find} onChange={(e) => setFind(e.target.value)} />
          <div className="scroll"><table>
            <thead><tr>{["SKU", "Product", "Category", "Size", "Colour", "Price", "Stock"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{stock.filter((r) => `${r.name} ${r.sku}`.toLowerCase().includes(find.toLowerCase())).map((r) => (
              <tr key={r.sku} className={r.qty <= 5 ? "low" : ""}><td>{r.sku}</td><td>{r.name}</td><td>{r.category}</td><td>{r.size}</td><td>{r.colour}</td><td>₹{r.price}</td><td>{r.qty}</td></tr>
            ))}</tbody>
          </table></div>
        </section>
        <aside>
          <h2>Owner assistant</h2>
          <div className="log" aria-live="polite">{log.map((m, i) => <p key={i} className={m.bot ? "bot" : "me"}>{m.text}</p>)}</div>
          <div className="chips">{ASK.map((q) => <button key={q} onClick={() => send(q)}>{q}</button>)}</div>
          <form onSubmit={(e) => { e.preventDefault(); send(text); }}><input value={text} onChange={(e) => setText(e.target.value)} aria-label="Message" placeholder="Ask or command" /><button>Send</button></form>
        </aside>
      </div>
    </main>
  );
}
