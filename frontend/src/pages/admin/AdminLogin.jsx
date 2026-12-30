import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { adminApi, adminError, setToken } from "../../api/adminApi";
import { Btn, Field, inputCls } from "../../components/admin/ui";

export default function AdminLogin() {
  const nav = useNavigate();
  const [f, setF] = useState({ username: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setError("");
    try { const r = await adminApi.login(f.username, f.password); setToken(r.token); nav("/admin-panel"); }
    catch (er) { setError(adminError(er)); } finally { setBusy(false); }
  };
  return (
    <div className="theme-admin min-h-screen bg-light-surface flex items-center justify-center p-4 font-body">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl bg-light-surface-container-lowest border border-light-outline-variant shadow-lg overflow-hidden">
        <div className="bg-light-primary text-light-on-primary px-6 py-5 flex items-center gap-3">
          <span className="w-10 h-10 rounded-full bg-light-primary-container inline-flex items-center justify-center"><span className="material-symbols-outlined" aria-hidden="true">admin_panel_settings</span></span>
          <div><h1 className="font-display text-headline-sm">HS Clothes Store</h1><p className="text-body-sm text-light-on-primary-container">Admin sign in</p></div>
        </div>
        <div className="p-6 flex flex-col gap-4">
          <Field label="Username"><input className={inputCls} autoFocus autoComplete="username" value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} required /></Field>
          <Field label="Password"><input className={inputCls} type="password" autoComplete="current-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required /></Field>
          {error && <p role="alert" className="text-body-sm text-light-error">{error}</p>}
          <button type="submit" disabled={busy} className="px-4 py-2.5 rounded-full bg-light-primary text-light-on-primary text-label-lg hover:bg-light-primary-container disabled:opacity-50">{busy ? "Signing in…" : "Sign in"}</button>
          <Link to="/" className="text-center text-body-sm text-light-secondary hover:underline">← Back to the store</Link>
        </div>
      </form>
    </div>
  );
}
