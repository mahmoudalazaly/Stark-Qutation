import { Routes, Route, Navigate, Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";
import Login       from "./pages/Login.jsx";
import SSOLanding  from "./pages/SSOLanding.jsx";
import Dashboard   from "./pages/Dashboard.jsx";
import Orders      from "./pages/Orders.jsx";
import OrderDetail from "./pages/OrderDetail.jsx";
import Admin       from "./pages/Admin.jsx";
import {
  LayoutDashboard, ClipboardList, Settings, LogOut, Building2,
} from "lucide-react";


function Protected({ children, roles }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-8 text-slate-500">Loading…</div>;
  if (!user)  return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <div className="p-8 text-rose-600">Not authorized.</div>;
  return children;
}


function Layout({ children }) {
  const { user, logout } = useAuth();
  const loc = useLocation();
  const nav = useNavigate();

  const NavLink = ({ to, icon: Icon, label }) => {
    const active = loc.pathname === to || loc.pathname.startsWith(to + "/");
    return (
      <Link to={to}
            className={`flex items-center gap-3 px-4 py-2 rounded-md transition ${
              active ? "bg-brand-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
        <Icon size={18} /> {label}
      </Link>
    );
  };

  return (
    <div className="min-h-screen flex">
      <aside className="w-60 bg-white border-r border-slate-200 flex flex-col">
        <div className="px-6 py-5 border-b border-slate-200">
          <div className="flex items-center gap-2">
            <Building2 className="text-brand-600" />
            <div>
              <div className="font-bold text-slate-800 text-lg leading-tight">Stark</div>
              <div className="text-xs text-slate-500 -mt-0.5">Quotation System</div>
            </div>
          </div>
        </div>

        <nav className="p-3 space-y-1 flex-1">
          <NavLink to="/"       icon={LayoutDashboard} label="Dashboard" />
          <NavLink to="/orders" icon={ClipboardList}   label="Orders" />
          {user?.role === "admin" && <NavLink to="/admin" icon={Settings} label="Admin" />}
        </nav>

        <div className="p-3 border-t border-slate-200">
          <div className="px-3 py-2 text-xs text-slate-500 truncate">{user?.email}</div>
          <div className="px-3 pb-2 text-xs">
            <span className="badge bg-brand-100 text-brand-800 capitalize">{user?.role}</span>
          </div>
          <button onClick={() => { logout(); nav("/login"); }}
                  className="btn-ghost w-full justify-center">
            <LogOut size={16} /> Sign out
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-auto">
        <div className="max-w-7xl mx-auto p-8">{children}</div>
      </main>
    </div>
  );
}


export default function App() {
  return (
    <Routes>
      <Route path="/login"       element={<Login />} />
      <Route path="/sso-landing" element={<SSOLanding />} />

      <Route path="/" element={
        <Protected><Layout><Dashboard /></Layout></Protected>
      } />
      <Route path="/orders" element={
        <Protected><Layout><Orders /></Layout></Protected>
      } />
      <Route path="/orders/:id" element={
        <Protected><Layout><OrderDetail /></Layout></Protected>
      } />
      <Route path="/admin" element={
        <Protected roles={["admin"]}><Layout><Admin /></Layout></Protected>
      } />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
