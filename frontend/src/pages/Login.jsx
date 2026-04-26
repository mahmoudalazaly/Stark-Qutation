import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { api } from "../api/client.js";
import { Building2 } from "lucide-react";

export default function Login() {
  const { login, config } = useAuth();
  const nav = useNavigate();
  const [email, setEmail]   = useState("");
  const [pw, setPw]         = useState("");
  const [error, setError]   = useState("");
  const [busy, setBusy]     = useState(false);

  const onSubmit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      await login(email, pw);
      nav("/");
    } catch (err) {
      setError(err?.response?.data?.detail || "Login failed");
    } finally { setBusy(false); }
  };

  const onM365 = async () => {
    try {
      const { data } = await api.get("/auth/m365/login");
      window.location.href = data.auth_url;
    } catch (err) {
      setError(err?.response?.data?.detail || "M365 login failed");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-brand-50 to-slate-100">
      <div className="w-full max-w-md card p-8">
        <div className="flex items-center justify-center gap-2 mb-2">
          <Building2 size={28} className="text-brand-600" />
          <div className="text-2xl font-bold text-slate-800">Stark Technology</div>
        </div>
        <div className="text-center text-slate-500 mb-6">Quotation & Order Management</div>

        {error && <div className="mb-4 p-3 bg-rose-50 text-rose-700 rounded text-sm">{error}</div>}

        <form onSubmit={onSubmit} className="space-y-3">
          <div>
            <label className="label">Email</label>
            <input className="input" type="email" required value={email}
                   onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="label">Password</label>
            <input className="input" type="password" required value={pw}
                   onChange={(e) => setPw(e.target.value)} />
          </div>
          <button className="btn-primary w-full justify-center" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>

        {config?.m365_enabled && (
          <>
            <div className="my-4 flex items-center gap-3 text-xs text-slate-400">
              <div className="flex-1 h-px bg-slate-200" /> OR <div className="flex-1 h-px bg-slate-200" />
            </div>
            <button onClick={onM365} className="btn-ghost w-full justify-center">
              Sign in with Microsoft 365
            </button>
          </>
        )}
      </div>
    </div>
  );
}
