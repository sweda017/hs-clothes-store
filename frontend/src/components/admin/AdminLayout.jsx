import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { adminApi, getToken, setToken } from "../../api/adminApi";
import AdminChatWidget from "./AdminChatWidget";
import { AdminProvider } from "./ui";

const NAV = [
  { to: "/admin-panel", label: "Dashboard", end: true },
  { to: "/admin-panel/catalog", label: "Catalog" },
  { to: "/admin-panel/stocks", label: "Stocks" },
  { to: "/admin-panel/orders", label: "Orders" },
  { to: "/admin-panel/returns", label: "Returns & FAQs" },
  { to: "/admin-panel/offers", label: "Coupons" },
];

export default function AdminLayout() {
  const nav = useNavigate();
  const dash = useLocation().pathname.replace(/\/$/, "") === "/admin-panel";
  const [low, setLow] = useState(0);
  useEffect(() => {
    const load = () => getToken() && adminApi.dashboard?.().then((s) => setLow(s.low_stock + s.out_of_stock)).catch(() => {});
    load(); window.addEventListener("hs-data-changed", load);
    return () => window.removeEventListener("hs-data-changed", load);
  }, []);
  if (!getToken()) return <Navigate to="/admin-panel/login" replace />;
  const link = ({ isActive }) => `inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-label-md font-bold shrink-0 ${isActive ? "bg-light-surface-container-lowest text-light-primary" : "text-light-on-primary-container hover:bg-light-primary-container hover:text-light-on-primary"}`;
  return (
    <div className="theme-admin min-h-screen bg-light-surface text-light-on-surface font-body">
      <AdminProvider>
        <header className="sticky top-0 z-30 bg-light-primary text-light-on-primary shadow-md">
          <div className="max-w-7xl mx-auto px-page-margin py-3 flex flex-wrap items-center gap-x-gutter-lg gap-y-2">
            <Link to="/admin-panel" className="flex items-center gap-2 font-display text-headline-sm">
                            HS Clothes Store
              <span className="px-2.5 py-0.5 rounded-full bg-light-secondary-container text-light-on-secondary-container text-label-sm">Admin</span>
            </Link>
            <nav aria-label="Admin" className="order-3 lg:order-none w-full lg:w-auto flex flex-wrap items-center gap-1">
              {NAV.map((n) => <NavLink key={n.to} to={n.to} end={n.end} className={link}>{n.label}{n.label === "Stocks" && low > 0 && <span className="px-1.5 rounded-full bg-light-error text-light-on-error text-label-sm" title="Low or out of stock">{low}</span>}</NavLink>)}
            </nav>
            <div className="ml-auto flex items-center gap-2">
              <Link to="/" className="px-3 py-1.5 rounded-full text-label-lg text-light-on-primary-container hover:bg-light-primary-container hover:text-light-on-primary">View store</Link>
              <button type="button" onClick={() => window.dispatchEvent(new Event("hs-open-chat"))} className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-light-secondary text-light-on-secondary text-label-md font-bold"><span className="material-symbols-outlined text-[15px]" aria-hidden="true">smart_toy</span>AI Copilot</button>
              <button type="button" onClick={() => { setToken(""); nav("/admin-panel/login"); }} className="px-3 py-1.5 rounded-full bg-light-primary-container text-label-lg hover:opacity-90">Sign out</button>
            </div>
          </div>
        </header>
        <main className={dash ? "px-3 py-2 xl:pr-24" : "max-w-7xl mx-auto px-page-margin py-gutter-lg pb-28"}><Outlet /></main>
        <footer hidden={dash} className="border-t border-light-outline-variant bg-light-surface-container-low text-body-sm text-light-on-surface-variant">
          <div className="max-w-7xl mx-auto px-page-margin py-4 flex justify-between flex-wrap gap-2"><span>HS Clothes Store · Admin portal · Chennai</span><span>Changes here update the website and chatbot instantly</span></div>
        </footer>
        <AdminChatWidget />
      </AdminProvider>
    </div>
  );
}
