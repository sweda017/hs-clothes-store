import { Route, Routes } from "react-router-dom";
import AdminLayout from "./components/admin/AdminLayout";
import Layout from "./components/layout/Layout";
import AdminLogin from "./pages/admin/AdminLogin";
import Catalog from "./pages/admin/Catalog";
import Dashboard from "./pages/admin/Dashboard";
import Offers from "./pages/admin/Offers";
import Orders from "./pages/admin/Orders";
import ReturnsFaqs from "./pages/admin/ReturnsFaqs";
import Stocks from "./pages/admin/Stocks";
import Bag from "./pages/Bag";
import Home from "./pages/Home";
import ProductDetail, { SizeFinderRedirect } from "./pages/ProductDetail";
import Returns from "./pages/Returns";

export default function App() {
  return (
    <Routes>
      {/* Admin block: same site, navy colours, /admin-panel (Django's own admin stays at /admin/) */}
      <Route path="admin-panel/login" element={<AdminLogin />} />
      <Route path="admin-panel" element={<AdminLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="catalog" element={<Catalog />} />
        <Route path="stocks" element={<Stocks />} />
        <Route path="orders" element={<Orders />} />
        <Route path="returns" element={<ReturnsFaqs />} />
        <Route path="offers" element={<Offers />} />
      </Route>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="product/:id" element={<ProductDetail />} />
        <Route path="size-finder" element={<SizeFinderRedirect />} />
        <Route path="bag" element={<Bag />} />
        <Route path="returns" element={<Returns />} />
        <Route path="*" element={<p className="py-section text-center font-headline text-headline-md">Page not found</p>} />
      </Route>
    </Routes>
  );
}
