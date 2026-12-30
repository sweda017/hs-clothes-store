
import { useEffect, useMemo, useState } from "react";

const money = n => "₹" + Number(n || 0).toLocaleString("en-IN", {maximumFractionDigits:0});
const API="/api/clothing/owner/";
export default function Admin(){
 const [credentials,setCredentials]=useState(()=>sessionStorage.getItem("hsOwnerAuth")||"");
 const [user,setUser]=useState(""); const [pass,setPass]=useState("");
 const [tab,setTab]=useState("Overview"); const [dash,setDash]=useState(null);
 const [products,setProducts]=useState([]); const [categories,setCategories]=useState([]); const [brands,setBrands]=useState([]);
 const [orders,setOrders]=useState([]); const [customers,setCustomers]=useState([]);
 const [chat,setChat]=useState([{role:"bot",text:"Hello! I’m your HS Store business assistant. Ask me about sales, revenue, stock, customers, orders, returns or business performance. You can also use Inventory to add products and update stock."}]);
 const [question,setQuestion]=useState(""); const [error,setError]=useState(""); const [busy,setBusy]=useState(false);
 const [showAdd,setShowAdd]=useState(false);
 const [form,setForm]=useState({name:"",category_id:"",brand_id:"",price:"",colour:"Black",description:"",sizes:"S,M,L,XL",stock:"10"});
 const [imageFile,setImageFile]=useState(null);
 const auth=credentials;
 async function api(path,options={}){
   const headers={...(options.body instanceof FormData?{}:{"Content-Type":"application/json"}),...(auth?{Authorization:"Basic "+auth}:{}) ,...(options.headers||{})};
   const res=await fetch(API+path,{...options,headers});
   if(res.status===401||res.status===403) throw new Error("Login failed or this account is not a Django staff/superuser account.");
   const data=await res.json(); if(!res.ok) throw new Error(data.error||"Request failed"); return data;
 }
 async function load(){
   setError("");setBusy(true);
   try{
    const d=await api("dashboard/");setDash(d);
    const p=await api("products/");setProducts(p.products);setCategories(p.categories);setBrands(p.brands);
    const o=await api("orders/");setOrders(o.orders);
    const c=await api("customers/");setCustomers(c.customers);
   }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 useEffect(()=>{if(auth)load()},[auth]);
 function login(e){e.preventDefault();const value=btoa(unescape(encodeURIComponent(user+":"+pass)));sessionStorage.setItem("hsOwnerAuth",value);setCredentials(value)}
 async function updateStock(id,value){try{await api("stock/"+id+"/",{method:"PATCH",body:JSON.stringify({stock:value})});await load()}catch(e){setError(e.message)}}
 async function addProduct(e){e.preventDefault();try{
   const variants=form.sizes.split(",").map(s=>s.trim()).filter(Boolean).map((size,i)=>({size,colour:form.colour,stock:Number(form.stock),sku:`HS-${Date.now()}-${i}`}));
   const payload=new FormData();
   Object.entries({...form,price:String(Number(form.price)),category_id:String(Number(form.category_id)),brand_id:String(Number(form.brand_id)),variants:JSON.stringify(variants)}).forEach(([k,v])=>payload.append(k,v));
   if(imageFile)payload.append("image",imageFile);
   await api("products/",{method:"POST",body:payload});
   setShowAdd(false);setForm({name:"",category_id:"",brand_id:"",price:"",colour:"Black",description:"",sizes:"S,M,L,XL",stock:"10"});await load();
 }catch(e){setError(e.message)}}
 async function ask(e){e.preventDefault();if(!question.trim())return;const q=question.trim();setChat(v=>[...v,{role:"user",text:q}]);setQuestion("");try{const d=await api("chat/",{method:"POST",body:JSON.stringify({message:q})});setChat(v=>[...v,{role:"bot",text:d.reply}]);}catch(err){setChat(v=>[...v,{role:"bot",text:err.message}])}}
 async function changeOrder(id,status){try{await api("orders/",{method:"PATCH",body:JSON.stringify({id,status})});await load()}catch(e){setError(e.message)}}
 if(!auth)return <div className="owner-login"><form onSubmit={login}><div className="owner-mark">HS</div><p className="owner-eyebrow">HS CLOTHES STORE</p><h1>Owner workspace</h1><p>Sign in with your Django staff account.</p><label>Username<input value={user} onChange={e=>setUser(e.target.value)} required/></label><label>Password<input type="password" value={pass} onChange={e=>setPass(e.target.value)} required/></label><button className="owner-primary">Sign in</button><a href="/">← Back to store</a></form></div>;
 const nav=["Overview","Inventory","Orders","Customers","AI Assistant"];
 return <div className="owner-shell">
  <aside className="owner-sidebar"><div className="owner-brand"><span>HS</span><div><b>HS CLOTHES</b><small>OWNER STUDIO</small></div></div><div className="owner-label">WORKSPACE</div>{nav.map((n,i)=><button key={n} className={tab===n?"selected":""} onClick={()=>setTab(n)}><span>{["▦","▤","▣","♙","✧"][i]}</span>{n}</button>)}<div className="owner-side-bottom"><div className="owner-online"></div>Store connected<a href="/">View storefront ↗</a><button onClick={()=>{sessionStorage.removeItem("hsOwnerAuth");setCredentials("")}}>Sign out</button></div></aside>
  <main className="owner-main"><header className="owner-top"><div><p>HS CLOTHES STORE / OWNER</p><h1>{tab}</h1></div><div className="owner-top-right"><span>Chennai · IST</span><button onClick={load}>↻ Refresh</button><div className="owner-avatar">O</div></div></header>
  {error&&<div className="owner-error">{error}</div>}
  {busy&&!dash?<p>Loading store data…</p>:null}
  {tab==="Overview"&&dash&&<section>
   <div className="owner-welcome"><div><span>BUSINESS SNAPSHOT</span><h2>Your store, at a glance.</h2><p>Live figures calculated from your HS Clothes Store database.</p></div><div className="owner-welcome-icon">✦</div></div>
   <div className="owner-kpis">{[["Total revenue",money(dash.revenue),"↗","All non-cancelled orders"],["This month",money(dash.month_revenue),"◷","Month to date"],["Orders",dash.orders,"▣",`${dash.today_orders} placed today`],["Available stock",dash.stock_units,"▤",`${dash.products} active products`]].map(x=><article className="owner-kpi" key={x[0]}><div><span>{x[0]}</span><b>{x[1]}</b><small>{x[3]}</small></div><i>{x[2]}</i></article>)}</div>
   <div className="owner-panels"><article className="owner-panel owner-chart"><div className="owner-panel-head"><div><h3>Revenue overview</h3><p>Monthly sales · last six months</p></div><b>{money(dash.month_revenue)}</b></div><div className="owner-bars">{dash.monthly.map(x=><div className="owner-bar-col" key={x.month}><div className="owner-bar-value">{x.revenue?Math.round(x.revenue/1000)+"k":""}</div><div className="owner-bar" style={{height:Math.max(5,(x.revenue/Math.max(1,...dash.monthly.map(m=>m.revenue)))*145)}}></div><small>{x.month.slice(5)}</small></div>)}</div></article>
   <article className="owner-panel"><div className="owner-panel-head"><div><h3>Top products</h3><p>By recorded sales revenue</p></div></div>{dash.top_products.length?dash.top_products.map((x,i)=><div className="owner-rank" key={x.name}><b>{String(i+1).padStart(2,"0")}</b><span>{x.name}<small>{x.units} units sold</small></span><strong>{money(x.revenue)}</strong></div>):<p className="owner-muted">No sales recorded yet.</p>}</article></div>
   <article className="owner-panel"><div className="owner-panel-head"><div><h3>Inventory attention</h3><p>Products with five or fewer units</p></div><button onClick={()=>setTab("Inventory")}>Manage inventory →</button></div>{dash.low_stock.length?dash.low_stock.map(x=><div className="owner-low" key={x.id}><span>{x.name}</span><b>{x.stock_total??0} units</b><em>Restock soon</em></div>):<p className="owner-muted">No low-stock products detected.</p>}</article>
   <p className="owner-footnote">Data notes: {dash.notes.join(" ")}</p>
  </section>}
  {tab==="Inventory"&&<section><div className="owner-section-head"><div><h2>Products & stock</h2><p>Manage your catalogue and size-wise inventory.</p></div><button className="owner-primary" onClick={()=>setShowAdd(!showAdd)}>＋ Add product</button></div>
   {showAdd&&<form className="owner-add-form" onSubmit={addProduct}><h3>Add a product</h3><div className="owner-form-grid"><label>Product name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Price (₹)<input required type="number" min="0" step=".01" value={form.price} onChange={e=>setForm({...form,price:e.target.value})}/></label><label>Category<select required value={form.category_id} onChange={e=>setForm({...form,category_id:e.target.value})}><option value="">Choose category</option>{categories.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select></label><label>Brand<select required value={form.brand_id} onChange={e=>setForm({...form,brand_id:e.target.value})}><option value="">Choose brand</option>{brands.map(b=><option value={b.id} key={b.id}>{b.name}</option>)}</select></label><label>Colour<input value={form.colour} onChange={e=>setForm({...form,colour:e.target.value})}/></label><label>Sizes (comma separated)<input value={form.sizes} onChange={e=>setForm({...form,sizes:e.target.value})}/></label><label>Opening stock per size<input type="number" min="0" value={form.stock} onChange={e=>setForm({...form,stock:e.target.value})}/></label><label>Description<input value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/></label><label>Product image<input type="file" accept="image/*" onChange={e=>setImageFile(e.target.files?.[0]||null)}/></label></div><button className="owner-primary">Save product</button><button type="button" className="owner-quiet" onClick={()=>setShowAdd(false)}>Cancel</button></form>}
   <div className="owner-panel owner-table-wrap"><table className="owner-table"><thead><tr><th>Product</th><th>Category / Brand</th><th>Price</th><th>Size</th><th>Colour</th><th>Available stock</th><th>Update stock</th></tr></thead><tbody>{products.map(p=>p.variants.map(v=><tr key={v.id}><td><b>{p.name}</b><small>SKU {v.sku}</small></td><td>{p.category}<small>{p.brand}</small></td><td>{money(p.price)}</td><td>{v.size}</td><td>{v.colour}</td><td><span className={v.stock<=5?"owner-stock-low":"owner-stock"}>{v.stock}</span></td><td><input aria-label={"Stock "+p.name+" "+v.size} type="number" min="0" defaultValue={v.stock} onBlur={e=>{if(Number(e.target.value)!==v.stock)updateStock(v.id,e.target.value)}}/></td></tr>))}</tbody></table>{!products.length&&<p className="owner-muted">No products found.</p>}</div>
  </section>}
  {tab==="Orders"&&<section><div className="owner-section-head"><div><h2>Order management</h2><p>Review orders and update fulfilment status.</p></div></div><div className="owner-panel owner-table-wrap"><table className="owner-table"><thead><tr><th>Order</th><th>Customer</th><th>Items</th><th>Amount</th><th>Placed</th><th>Status</th></tr></thead><tbody>{orders.map(o=><tr key={o.id}><td><b>{o.code}</b></td><td>{o.customer}<small>{o.phone}</small></td><td>{o.items.map(i=>`${i.name} (${i.size}) ×${i.qty}`).join(", ")}</td><td>{money(o.total)}</td><td>{new Date(o.date).toLocaleDateString("en-IN")}</td><td><select value={o.status} onChange={e=>changeOrder(o.id,e.target.value)}>{["placed","packed","shipped","delivered","cancelled"].map(s=><option key={s}>{s}</option>)}</select></td></tr>)}</tbody></table></div></section>}
  {tab==="Customers"&&<section><div className="owner-section-head"><div><h2>Customers</h2><p>Customer directory and recorded purchase value.</p></div></div><div className="owner-panel owner-table-wrap"><table className="owner-table"><thead><tr><th>Customer</th><th>Phone</th><th>Email</th><th>Orders</th><th>Total spent</th></tr></thead><tbody>{customers.map(c=><tr key={c.id}><td><b>{c.name||"Customer"}</b></td><td>{c.phone}</td><td>{c.email}</td><td>{c.orders}</td><td>{money(c.spent)}</td></tr>)}</tbody></table></div></section>}
  {tab==="AI Assistant"&&<section className="owner-chat-page"><div className="owner-chat-intro"><span>✧ OWNER COPILOT</span><h2>Ask your business anything.</h2><p>Get answers from recorded store data, not invented figures.</p></div><div className="owner-chatbox"><div className="owner-chat-messages">{chat.map((m,i)=><div className={"owner-message "+m.role} key={i}><b>{m.role==="bot"?"HS AI":"YOU"}</b><p>{m.text}</p></div>)}</div><div className="owner-suggestions">{["What is my total sales revenue?","Which products need restocking?","Show my order status summary","Give me a business performance summary"].map(s=><button key={s} onClick={()=>setQuestion(s)}>{s}</button>)}</div><form onSubmit={ask} className="owner-chat-input"><input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about sales, products, stock, customers…" /><button className="owner-primary">Send ↑</button></form></div></section>}
  </main>
 </div>
}
