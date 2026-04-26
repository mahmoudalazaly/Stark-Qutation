import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import { Plus, Filter } from "lucide-react";

const STATUS_BADGE = {
  in_progress: "bg-amber-100 text-amber-800",
  completed:   "bg-emerald-100 text-emerald-800",
};

export default function Orders() {
  const [orders, setOrders] = useState([]);
  const [client, setClient] = useState("");
  const [status, setStatus] = useState("");
  const [q, setQ]           = useState("");
  const [busy, setBusy]     = useState(false);
  const nav = useNavigate();
  const [showNew, setShowNew] = useState(false);

  const load = () => {
    setBusy(true);
    const params = {};
    if (client) params.client = client;
    if (status) params.status = status;
    if (q)      params.q = q;
    api.get("/orders", { params })
      .then(r => setOrders(r.data))
      .finally(() => setBusy(false));
  };

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [client, status]);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Orders</h1>
          <p className="text-slate-500">All orders with 5-stage progress tracking.</p>
        </div>
        <button className="btn-primary" onClick={() => setShowNew(true)}>
          <Plus size={18}/> New Order
        </button>
      </div>

      <div className="card p-4 flex flex-wrap gap-3 items-end">
        <div>
          <label className="label">Search</label>
          <input className="input w-64" placeholder="Order or client name"
                 value={q} onChange={(e) => setQ(e.target.value)}
                 onKeyDown={(e) => e.key === "Enter" && load()} />
        </div>
        <div>
          <label className="label">Client</label>
          <input className="input w-56" placeholder="Filter by client"
                 value={client} onChange={(e) => setClient(e.target.value)} />
        </div>
        <div>
          <label className="label">Status</label>
          <select className="input w-44" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
          </select>
        </div>
        <button className="btn-ghost" onClick={load}><Filter size={16}/> Apply</button>
      </div>

      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-left text-slate-600">
            <tr>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Client</th>
              <th className="px-4 py-3">Progress</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Created</th>
            </tr>
          </thead>
          <tbody>
            {orders.map(o => (
              <tr key={o.id} className="border-t border-slate-100 hover:bg-slate-50 cursor-pointer"
                  onClick={() => nav(`/orders/${o.id}`)}>
                <td className="px-4 py-3 font-medium text-slate-800">{o.name}</td>
                <td className="px-4 py-3 text-slate-600">{o.client_name}</td>
                <td className="px-4 py-3">
                  <ProgressBar done={o.stages_completed} total={o.stages_total} />
                </td>
                <td className="px-4 py-3">
                  <span className={`badge ${STATUS_BADGE[o.status]}`}>
                    {o.status === "in_progress" ? "In Progress" : "Completed"}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-500">
                  {new Date(o.created_at).toLocaleDateString()}
                </td>
              </tr>
            ))}
            {!busy && orders.length === 0 && (
              <tr><td colSpan="5" className="px-4 py-8 text-center text-slate-400">
                No orders yet. Click <b>New Order</b> to create one.
              </td></tr>
            )}
          </tbody>
        </table>
      </div>

      {showNew && <NewOrderModal onClose={() => setShowNew(false)}
                                 onCreated={(id) => nav(`/orders/${id}`)} />}
    </div>
  );
}

function ProgressBar({ done, total }) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className="w-48">
      <div className="h-2 bg-slate-200 rounded overflow-hidden">
        <div className="h-2 bg-brand-500" style={{ width: `${pct}%` }} />
      </div>
      <div className="text-xs text-slate-500 mt-1">{done}/{total} stages</div>
    </div>
  );
}

function NewOrderModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    name: "", client_name: "", client_attention_name: "",
    client_attention_email: "", client_address: "", client_city: "",
    currency: "EGP",
  });
  const [err, setErr]   = useState("");
  const [busy, setBusy] = useState(false);

  const update = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/orders", { ...form, bom_items: [] });
      onCreated(data.id);
    } catch (ex) {
      setErr(ex?.response?.data?.detail || "Failed to create order");
    } finally { setBusy(false); }
  };

  return (
    <Modal title="Create Order" onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {err && <div className="p-2 bg-rose-50 text-rose-700 rounded text-sm">{err}</div>}
        <Field label="Order name *">
          <input className="input" required value={form.name} onChange={update("name")} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Client name *">
            <input className="input" required value={form.client_name} onChange={update("client_name")} />
          </Field>
          <Field label="Attention person">
            <input className="input" value={form.client_attention_name} onChange={update("client_attention_name")} />
          </Field>
          <Field label="Attention email">
            <input className="input" type="email" value={form.client_attention_email} onChange={update("client_attention_email")} />
          </Field>
          <Field label="City">
            <input className="input" value={form.client_city} onChange={update("client_city")} />
          </Field>
        </div>
        <Field label="Address">
          <input className="input" value={form.client_address} onChange={update("client_address")} />
        </Field>
        <Field label="Currency">
          <select className="input" value={form.currency} onChange={update("currency")}>
            <option value="EGP">EGP — Egyptian Pound</option>
            <option value="USD">USD — US Dollar</option>
          </select>
        </Field>
        <div className="text-xs text-slate-500">
          BOM items can be added on the next screen (or imported from Excel).
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? "Creating…" : "Create Order"}</button>
        </div>
      </form>
    </Modal>
  );
}

function Field({ label, children }) {
  return <div><label className="label">{label}</label>{children}</div>;
}

function Modal({ title, children, onClose }) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50" onClick={onClose}>
      <div className="card w-full max-w-xl p-5" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-lg font-semibold text-slate-800">{title}</h3>
          <button className="text-slate-400 hover:text-slate-600" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export { Modal, Field };
