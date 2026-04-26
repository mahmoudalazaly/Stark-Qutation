import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, PieChart, Pie, Cell, Legend,
} from "recharts";

const STAGE_LABELS = {
  bom: "BOM", send_offer: "Send Offer", approval: "Approval",
  delivery: "Delivery", invoice: "Invoice",
};
const STATUS_COLORS = { in_progress: "#f59e0b", completed: "#10b981" };

export default function Dashboard() {
  const [client, setClient]   = useState("");
  const [status, setStatus]   = useState("");
  const [clients, setClients] = useState([]);
  const [data, setData]       = useState(null);
  const [err, setErr]         = useState("");

  const load = () => {
    const params = {};
    if (client) params.client = client;
    if (status) params.status = status;
    api.get("/dashboard/summary", { params })
      .then(r => setData(r.data))
      .catch(e => setErr(e?.response?.data?.detail || "Failed to load dashboard"));
  };

  useEffect(() => { api.get("/dashboard/clients").then(r => setClients(r.data)); }, []);
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [client, status]);

  if (err)   return <div className="p-4 bg-rose-50 text-rose-700 rounded">{err}</div>;
  if (!data) return <div>Loading…</div>;

  const statusData = [
    { name: "In Progress", value: data.totals.in_progress, color: STATUS_COLORS.in_progress },
    { name: "Completed",   value: data.totals.completed,   color: STATUS_COLORS.completed },
  ];
  const stageData = Object.entries(data.by_stage || {}).map(([k, v]) => ({
    stage: STAGE_LABELS[k] || k, completed: v,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Dashboard</h1>
        <p className="text-slate-500">Visualize orders status and track progress.</p>
      </div>

      {/* Filters */}
      <div className="card p-4 flex flex-wrap items-end gap-4">
        <div>
          <label className="label">Client</label>
          <input list="clients" className="input w-64" value={client}
                 onChange={(e) => setClient(e.target.value)}
                 placeholder="All clients" />
          <datalist id="clients">
            {clients.map(c => <option key={c} value={c} />)}
          </datalist>
        </div>
        <div>
          <label className="label">Status</label>
          <select className="input w-48" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
          </select>
        </div>
        <button className="btn-ghost" onClick={() => { setClient(""); setStatus(""); }}>
          Clear filters
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <KPI label="Total Orders"   value={data.totals.total} />
        <KPI label="In Progress"    value={data.totals.in_progress} color="text-amber-600" />
        <KPI label="Completed"      value={data.totals.completed}   color="text-emerald-600" />
        <KPI label="Quotations"     value={data.totals.quotations_generated} color="text-brand-600" />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-4">
          <h3 className="font-semibold mb-3">Orders by Status</h3>
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie data={statusData} dataKey="value" nameKey="name" outerRadius={90} label>
                {statusData.map((e, i) => <Cell key={i} fill={e.color} />)}
              </Pie>
              <Legend />
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4">
          <h3 className="font-semibold mb-3">Completed per Stage</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={stageData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="stage" /><YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="completed" fill="#167ea5" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4 lg:col-span-2">
          <h3 className="font-semibold mb-3">Monthly Order Volume (last 12 months)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={data.monthly_series || []}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" /><YAxis allowDecimals={false} />
              <Tooltip />
              <Line type="monotone" dataKey="orders" stroke="#0f5f80" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4 lg:col-span-2">
          <h3 className="font-semibold mb-3">Top Clients</h3>
          <table className="w-full text-sm">
            <thead><tr className="text-left text-slate-500">
              <th className="pb-2">Client</th><th className="pb-2 text-right">Orders</th>
            </tr></thead>
            <tbody>
              {(data.top_clients || []).map(c => (
                <tr key={c.client} className="border-t border-slate-100">
                  <td className="py-2">{c.client}</td>
                  <td className="py-2 text-right">{c.orders}</td>
                </tr>
              ))}
              {(!data.top_clients || data.top_clients.length === 0) && (
                <tr><td colSpan="2" className="py-4 text-center text-slate-400">No data</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function KPI({ label, value, color = "text-slate-800" }) {
  return (
    <div className="card p-4">
      <div className="text-sm text-slate-500">{label}</div>
      <div className={`text-3xl font-bold ${color}`}>{value}</div>
    </div>
  );
}
