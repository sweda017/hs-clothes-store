import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import config from "../../config/clothing.config";
import { useCart } from "../../context/CartContext";
import ChatWidget from "../chat/ChatWidget";

const NAV = [
  { to: "/", label: "Catalog", end: true },
  { to: "/size-finder", label: "Size Finder" },
  { to: "/bag", label: "Bag & Track Order" },
  { to: "/returns", label: "Returns & FAQs" },
];

function Header() {
  const { cart } = useCart();
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  useEffect(() => { if (pathname === "/") setQ(params.get("q") || ""); }, [params, pathname]);

  const submit = (e) => { e.preventDefault(); nav(q.trim() ? `/?q=${encodeURIComponent(q.trim())}#catalog` : "/#catalog"); };
  const link = ({ isActive }) =>
    `px-3 py-1.5 rounded-full text-label-lg transition-colors duration-state-change ${isActive ? "bg-light-primary-container text-light-on-primary" : "text-light-on-primary-container hover:bg-light-primary-container hover:text-light-on-primary"}`;

  return (
    <header className="sticky top-0 z-30 bg-light-primary text-light-on-primary shadow-md">
      <div className="max-w-[1200px] mx-auto px-page-margin py-3 flex flex-wrap items-center gap-x-gutter-lg gap-y-2">
        <Link to="/" className="flex items-center gap-2 font-display text-headline-sm text-light-on-primary">
          <span className="material-symbols-outlined text-[26px] text-light-secondary-container" aria-hidden="true">checkroom</span>
          HS Clothes Store
        </Link>
        <nav aria-label="Primary" className="order-3 lg:order-none w-full lg:w-auto flex flex-wrap items-center gap-1">
          {NAV.map((n) => <NavLink key={n.to} to={n.to} end={n.end} className={link}>{n.label}</NavLink>)}
        </nav>
        <form onSubmit={submit} className="ml-auto relative w-full sm:w-64 order-2 lg:order-none" role="search">
          <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-[18px] text-light-on-primary-container" aria-hidden="true">search</span>
          <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search products" placeholder="Search dresses, jeans, kurtas..."
            className="w-full pl-9 pr-3 py-1.5 rounded-full bg-light-primary-container border-transparent text-body-sm text-light-on-primary placeholder:text-light-on-primary-container focus:bg-light-surface-container-lowest focus:text-light-on-surface focus:placeholder:text-light-on-surface-variant" />
        </form>
        <Link to="/bag" aria-label={`Shopping bag, ${cart.count} items`} className="relative w-10 h-10 rounded-full hover:bg-light-primary-container inline-flex items-center justify-center order-1 lg:order-none">
          <span className="material-symbols-outlined" aria-hidden="true">shopping_bag</span>
          {cart.count > 0 && <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-sm inline-flex items-center justify-center">{cart.count}</span>}
        </Link>
      </div>
    </header>
  );
}

function Footer() {
  return (
    <footer className="mt-section bg-light-primary text-light-on-primary-container">
      <div className="max-w-[1200px] mx-auto px-page-margin py-gutter-xl grid gap-gutter-lg md:grid-cols-3 text-body-md">
        <div>
          <p className="font-display text-headline-sm text-light-on-primary">HS Clothes Store</p>
          <p className="pt-1">Men, Women &amp; Kids clothing, designed in Chennai. All prices in INR (₹).</p>
        </div>
        <div>
          <p className="text-label-lg text-light-on-primary pb-1">Visit our Chennai store</p>
          <p>42 Usman Road, T. Nagar, Chennai, Tamil Nadu 600017</p>
          <p>Open 10 AM – 8 PM IST, every day</p>
        </div>
        <div>
          <p className="text-label-lg text-light-on-primary pb-1">Help</p>
          <ul className="flex flex-col gap-1">
            <li><Link className="hover:text-light-on-primary" to="/size-finder">AI Size Finder</Link></li>
            <li><Link className="hover:text-light-on-primary" to="/bag">Track an order</Link></li>
            <li><Link className="hover:text-light-on-primary" to="/returns">Returns, exchanges &amp; FAQs</Link></li>
            <li><Link className="hover:text-light-on-primary" to="/admin-panel">Staff login</Link></li>
          </ul>
        </div>
      </div>
      <p className="border-t border-light-primary-container text-center text-body-sm py-3">© {new Date().getFullYear()} HS Clothes Store · Chennai, Tamil Nadu, India</p>
    </footer>
  );
}

function Toast() {
  const { toast } = useCart();
  if (!toast) return null;
  return (
    <div role="status" key={toast.id}
      className={`hs-pop fixed left-1/2 -translate-x-1/2 bottom-24 sm:bottom-6 z-50 max-w-[92vw] px-4 py-2.5 rounded-full shadow-lg text-body-md ${toast.kind === "error" ? "bg-light-error text-light-on-error" : "bg-light-inverse-surface text-light-inverse-on-surface"}`}>
      {toast.message}
    </div>
  );
}

export default function Layout() {
  const { pathname, hash } = useLocation();
  useEffect(() => { if (!hash) window.scrollTo(0, 0); }, [pathname, hash]);
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-light-surface focus:p-2">Skip to content</a>
      <Header />
      <main id="main" className="max-w-[1200px] mx-auto px-page-margin py-gutter-lg"><Outlet /></main>
      <Footer />
      <Toast />
      <ChatWidget />
    </>
  );
}
