import { Fragment, useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import { Plus, Trash2, Upload, Download, Send, FileText, ArrowLeft, RefreshCw } from "lucide-react";

const STAGE_LABELS = {
  bom: "BOM", send_offer: "Send Offer", approval: "Approval",
  delivery: "Delivery", invoice: "Invoice",
};

export default function OrderDetail() {
  const { id }   = useParams();
  const nav      = useNavigate();
  const { user } = useAuth();
  const [order, setOrder]     = useState(null);
  const [columns, setColumns] = useState([]);
  const [items, setItems]     = useState([]);
  const [currency, setCurrency] = useState("EGP");
  const [err, setErr]         = useState("");
  const [saving, setSaving]   = useState(false);
  const [quotations, setQuotations] = useState([]);
  const [submitOpen, setSubmitOpen] = useState(false);

  const load = async () => {
    const [o, cols] = await Promise.all([
      api.get(`/orders/${id}`),
      api.get("/bom/columns").catch(() => ({ data: [] })),
    ]);
    setOrder(o.data);
    setItems(o.data.bom_items);
    setCurrency(o.data.currency || "EGP");
    setColumns(cols.data && cols.data.length ? cols.data : DEFAULT_COLS);
  };

  useEffect(() => { load().catch(e => setErr(e?.response?.data?.detail || "Failed to load order")); }, [id]);

  const updateItem = (idx, key, val) => {
    setItems(items.map((it, i) => i === idx ? { ...it, [key]: val } : it));
  };
  const addRow = () => setItems([...items, emptyRow()]);
  const delRow = (idx) => setItems(items.filter((_, i) => i !== idx));

  const saveBOM = async () => {
    setSaving(true); setErr("");
    // Validate: Supplier Name is mandatory for every row
    const missingSupplier = items
      .map((it, i) => (!it.supplier || String(it.supplier).trim() === "" ? i + 1 : null))
      .filter(Boolean);
    if (missingSupplier.length) {
      setErr(`Supplier Name is required on row(s): ${missingSupplier.join(", ")}`);
      setSaving(false);
      return;
    }
    try {
      const cleaned = items.map(({ id, position, ...rest }) => ({
        ...rest,
        qty:        Number(rest.qty || 0),
        unit_cost:  Number(rest.unit_cost || 0),
        unit_price: Number(rest.unit_price || 0),
        vat_status: rest.vat_status === "inclusive" ? "inclusive" : "exclusive",
      }));
      const { data } = await api.patch(`/orders/${id}`, {
        bom_items: cleaned,
        currency,
      });
      setOrder(data);
      setItems(data.bom_items);
      setCurrency(data.currency || "EGP");
    } catch (e) {
      setErr(e?.response?.data?.detail || "Failed to save BOM");
    } finally { setSaving(false); }
  };

  const toggleStage = async (stageKey, isCompleted) => {
    try {
      await api.patch(`/orders/${id}/stages/${stageKey}`, { is_completed: !isCompleted });
      await load();
    } catch (e) { setErr(e?.response?.data?.detail || "Failed to update stage"); }
  };

  const importExcel = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await api.post("/bom/import-excel", fd);
      setItems([...items, ...data.items]);
    } catch (ex) { setErr(ex?.response?.data?.detail || "Failed to import Excel"); }
    e.target.value = "";
  };

  const loadQuotations = async () => {
    // quotations are embedded in the order relationship; re-fetch order for latest
    const { data } = await api.get(`/orders/${id}`);
    setOrder(data);
  };

  if (err)   return <div className="p-4 bg-rose-50 text-rose-700 rounded">{err}</div>;
  if (!order) return <div>Loading…</div>;

  const totalOurCost = items.reduce((s, it) => s + (Number(it.qty || 0) * Number(it.unit_cost  || 0)), 0);
  const totalEndUser = items.reduce((s, it) => s + (Number(it.qty || 0) * Number(it.unit_price || 0)), 0);
  const canSubmit = user?.role === "sales" || user?.role === "admin";
  const fmt = (n) => `${currency} ${Number(n).toLocaleString(undefined, { minimumFractionDigits: 2 })}`;

  return (
    <div className="space-y-5">
      <button className="btn-ghost" onClick={() => nav("/orders")}><ArrowLeft size={16}/> Back to orders</button>

      <div className="card p-5">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{order.name}</h1>
            <div className="text-slate-500 text-sm mt-1">
              {order.client_name} {order.client_attention_name && `• Attn: ${order.client_attention_name}`}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex flex-col items-end">
              <label className="text-xs text-slate-500 mb-1">Currency</label>
              <select
                className="input !py-1 !text-sm !w-24"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                title="Currency used for all amounts on this order and its quotation"
              >
                <option value="EGP">EGP</option>
                <option value="USD">USD</option>
              </select>
            </div>
            <span className={`badge ${order.status === "completed"
              ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
              {order.status === "completed" ? "Completed" : "In Progress"}
            </span>
          </div>
        </div>
      </div>

      {/* Stage tracker */}
      <div className="card p-5">
        <h3 className="font-semibold text-slate-700 mb-3">Workflow Stages</h3>
        <div className="flex flex-wrap gap-3">
          {order.stages.map(s => (
            <button key={s.stage_key}
                    onClick={() => toggleStage(s.stage_key, s.is_completed)}
                    className={`px-4 py-3 rounded-md border transition ${
                      s.is_completed
                        ? "bg-emerald-50 border-emerald-300 text-emerald-800"
                        : "bg-white border-slate-300 text-slate-700 hover:border-brand-400"}`}>
              <div className="flex items-center gap-2">
                <span className={`w-5 h-5 rounded-full flex items-center justify-center text-xs
                                 ${s.is_completed ? "bg-emerald-500 text-white" : "bg-slate-200 text-slate-600"}`}>
                  {s.position + 1}
                </span>
                <span className="font-medium">{STAGE_LABELS[s.stage_key]}</span>
              </div>
              <div className="text-xs mt-1 text-slate-500">
                {s.is_completed ? "Completed" : "Click to mark complete"}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* BOM grid */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-slate-700">Bill of Materials</h3>
          <div className="flex gap-2">
            <label className="btn-ghost cursor-pointer">
              <Upload size={16}/> Import Excel
              <input type="file" accept=".xlsx,.xlsm" className="hidden" onChange={importExcel} />
            </label>
            <button className="btn-ghost" onClick={addRow}><Plus size={16}/> Add row</button>
            <button className="btn-primary" onClick={saveBOM} disabled={saving}>
              {saving ? "Saving…" : "Save BOM"}
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 text-left text-slate-600">
                <th className="px-2 py-2 w-10">#</th>
                {columns.map(c => (
                  <Fragment key={c.key}>
                    <th className="px-2 py-2" style={{ minWidth: c.width }}>
                      {c.label} {c.required && <span className="text-rose-500">*</span>}
                    </th>
                    {c.key === "unit_cost" && (
                      <th className="px-2 py-2 bg-slate-100" style={{ minWidth: 140 }}>
                        Total (Our Cost)
                      </th>
                    )}
                    {c.key === "unit_price" && (
                      <th className="px-2 py-2 bg-slate-100" style={{ minWidth: 140 }}>
                        Total (End User)
                      </th>
                    )}
                  </Fragment>
                ))}
                <th className="px-2 py-2 w-10"></th>
              </tr>
            </thead>
            <tbody>
              {items.map((it, i) => {
                const qty   = Number(it.qty || 0);
                const lineC = qty * Number(it.unit_cost  || 0);
                const lineP = qty * Number(it.unit_price || 0);
                return (
                  <tr key={i} className="border-t border-slate-100">
                    <td className="px-2 py-1 text-slate-400">{i + 1}</td>
                    {columns.map(c => (
                      <Fragment key={c.key}>
                        <td className="px-2 py-1">
                          {c.type === "vat" ? (
                            <select className="input !py-1 !text-sm"
                                    value={it[c.key] || "exclusive"}
                                    onChange={(e) => updateItem(i, c.key, e.target.value)}>
                              <option value="exclusive">Excluding VAT</option>
                              <option value="inclusive">Including VAT</option>
                            </select>
                          ) : (
                            <input className={`input !py-1 !text-sm ${
                                     c.required && (it[c.key] === "" || it[c.key] == null)
                                       ? "!border-rose-400" : ""}`}
                                   type={c.type === "number" || c.type === "money" ? "number" : "text"}
                                   step={c.type === "money" ? "0.01" : "1"}
                                   value={it[c.key] ?? ""}
                                   onChange={(e) => updateItem(i, c.key, e.target.value)} />
                          )}
                        </td>
                        {c.key === "unit_cost" && (
                          <td className="px-2 py-1 text-right bg-slate-50 text-slate-700">
                            {fmt(lineC)}
                          </td>
                        )}
                        {c.key === "unit_price" && (
                          <td className="px-2 py-1 text-right bg-slate-50 text-slate-700">
                            {fmt(lineP)}
                          </td>
                        )}
                      </Fragment>
                    ))}
                    <td className="px-2 py-1">
                      <button className="text-rose-600 hover:text-rose-800" onClick={() => delRow(i)}>
                        <Trash2 size={16}/>
                      </button>
                    </td>
                  </tr>
                );
              })}
              {items.length === 0 && (
                <tr><td colSpan={columns.length + 4} className="py-6 text-center text-slate-400">
                  No BOM items yet. Click <b>Add row</b> or <b>Import Excel</b>.
                </td></tr>
              )}
            </tbody>
            {items.length > 0 && (
              <tfoot>
                <tr className="border-t-2 border-slate-200 bg-slate-50">
                  <td colSpan={columns.length + 3} className="px-2 py-2 text-right font-medium text-slate-700">
                    Total Our Cost (internal, not shown to client):
                  </td>
                  <td className="px-2 py-2 font-semibold text-slate-800 text-right">
                    {fmt(totalOurCost)}
                  </td>
                </tr>
                <tr className="bg-brand-50">
                  <td colSpan={columns.length + 3} className="px-2 py-2 text-right font-medium text-slate-700">
                    Total End User (appears in quotation, before VAT):
                  </td>
                  <td className="px-2 py-2 font-semibold text-slate-900 text-right">
                    {fmt(totalEndUser)}
                  </td>
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      </div>

      {/* Quotations */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-slate-700">Quotations</h3>
          {canSubmit && (
            <button className="btn-primary" onClick={() => setSubmitOpen(true)}
                    disabled={items.length === 0}>
              <FileText size={16}/> Submit Offer
            </button>
          )}
        </div>
        {order.quotations && order.quotations.length > 0 ? (
          <QuotationList quotations={order.quotations} currency={currency} onAction={loadQuotations} />
        ) : (
          <div className="text-slate-400 text-sm">No quotations created yet.</div>
        )}
      </div>

      {submitOpen && (
        <SubmitOfferModal
          order={order}
          onClose={() => setSubmitOpen(false)}
          onCreated={() => { setSubmitOpen(false); load(); }}
        />
      )}
    </div>
  );
}


function QuotationList({ quotations, currency, onAction }) {
  return (
    <table className="w-full text-sm">
      <thead><tr className="text-left text-slate-600">
        <th className="py-2">Reference</th>
        <th className="py-2">Subject</th>
        <th className="py-2 text-right">Grand Total</th>
        <th className="py-2">Created</th>
        <th className="py-2">Actions</th>
      </tr></thead>
      <tbody>
        {quotations.map(q => (
          <QuotationRow key={q.id} q={q} currency={currency} onAction={onAction} />
        ))}
      </tbody>
    </table>
  );
}

function QuotationRow({ q, currency, onAction }) {
  const [sendOpen, setSendOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const download = async () => {
    const r = await api.get(`/quotations/${q.id}/download`, { responseType: "blob" });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement("a"); a.href = url; a.download = q.filename;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  };

  const regenerate = async () => {
    setBusy(true);
    try { await api.post(`/quotations/${q.id}/regenerate`); onAction && onAction(); }
    finally { setBusy(false); }
  };

  return (
    <>
      <tr className="border-t border-slate-100">
        <td className="py-2 font-medium">{q.reference}</td>
        <td className="py-2 text-slate-600">{q.subject}</td>
        <td className="py-2 text-right">
          {currency || "EGP"} {q.grand_total.toLocaleString(undefined, { minimumFractionDigits: 2 })}
        </td>
        <td className="py-2 text-slate-500">{new Date(q.created_at).toLocaleDateString()}</td>
        <td className="py-2 space-x-2">
          <button className="btn-ghost !px-2 !py-1" onClick={download}><Download size={14}/> Download</button>
          <button className="btn-ghost !px-2 !py-1" onClick={regenerate} disabled={busy}>
            <RefreshCw size={14}/> Regenerate
          </button>
          <button className="btn-primary !px-2 !py-1" onClick={() => setSendOpen(true)}>
            <Send size={14}/> Send
          </button>
        </td>
      </tr>
      {sendOpen && <SendEmailModal q={q} onClose={() => setSendOpen(false)}
                                         onSent={() => { setSendOpen(false); onAction && onAction(); }} />}
    </>
  );
}


function SubmitOfferModal({ order, onClose, onCreated }) {
  const [choices, setChoices] = useState(null);
  const [form, setForm] = useState({
    payment_terms: "", currency_pricing: "", vat: "",
    delivery_timeline: "", validity: "", warranty_support: "",
  });
  const [err, setErr]   = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/quotations/terms-choices").then(r => {
      setChoices(r.data);
      setForm(f => ({
        ...f,
        payment_terms:     r.data.payment_terms[0]     || "",
        currency_pricing:  r.data.currency_pricing[0]  || "",
        vat:               r.data.vat[0]               || "",
        delivery_timeline: r.data.delivery_timeline[0] || "",
        validity:          r.data.validity[0]          || "",
        warranty_support:  r.data.warranty_support[0]  || "",
      }));
    });
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      await api.post(`/quotations/orders/${order.id}`, form);
      onCreated();
    } catch (ex) { setErr(ex?.response?.data?.detail || "Failed to create quotation"); }
    finally { setBusy(false); }
  };

  if (!choices) return null;

  const select = (key, label) => (
    <div>
      <label className="label">{label}</label>
      <select className="input" value={form[key]} onChange={(e) => setForm(f => ({ ...f, [key]: e.target.value }))}>
        {choices[key].map(v => <option key={v} value={v}>{v}</option>)}
      </select>
    </div>
  );

  return (
    <ModalWide title={`Submit offer for: ${order.name}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {err && <div className="p-2 bg-rose-50 text-rose-700 rounded text-sm">{err}</div>}
        <p className="text-sm text-slate-600">
          Choose the terms & conditions. A Word quotation will be generated with reference{" "}
          <code className="bg-slate-100 px-1 rounded">ST-QO-XXXX-YYYY</code> using this order's BOM.
        </p>
        {select("payment_terms",     "Payment Terms")}
        {select("currency_pricing",  "Currency & Pricing")}
        {select("vat",               "VAT")}
        {select("delivery_timeline", "Delivery / Timeline")}
        {select("validity",          "Validity (days)")}
        {select("warranty_support",  "Warranty / Support")}
        <div className="flex justify-end gap-2 pt-3">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? "Generating…" : "Generate Quotation"}</button>
        </div>
      </form>
    </ModalWide>
  );
}


function SendEmailModal({ q, onClose, onSent }) {
  const [to, setTo]     = useState("");
  const [cc, setCc]     = useState("");
  const [subject, setSubject] = useState(q.subject);
  const [body, setBody] = useState("");
  const [err, setErr]   = useState("");
  const [busy, setBusy] = useState(false);
  const [tpl, setTpl]   = useState(null);

  useEffect(() => {
    // Pre-fill from email template, but admin-only endpoint — try, ignore 403
    api.get("/admin/settings/email_template")
      .then(r => setTpl(r.data.value))
      .catch(() => setTpl({
        default_subject: "Quotation {reference}",
        default_body_html: "<p>Dear {attn_name},</p><p>Please find attached our quotation {reference}.</p>",
        signature_html: "<p>Stark Technology</p>",
      }));
  }, []);

  useEffect(() => {
    if (!tpl) return;
    const fill = (s) => (s || "")
      .replaceAll("{reference}", q.reference)
      .replaceAll("{subject}",  q.subject)
      .replaceAll("{attn_name}", q.order?.client_attention_name || "Sir/Madam");
    setSubject(fill(tpl.default_subject) || q.subject);
    setBody((fill(tpl.default_body_html) || "") + (tpl.signature_html || ""));
  }, [tpl]);

  const send = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      await api.post(`/quotations/${q.id}/send`, {
        to:      to.split(/[,;\s]+/).filter(Boolean),
        cc:      cc.split(/[,;\s]+/).filter(Boolean),
        subject,
        body_html: body,
      });
      onSent();
    } catch (ex) { setErr(ex?.response?.data?.detail || "Failed to send email"); }
    finally { setBusy(false); }
  };

  return (
    <ModalWide title={`Send quotation ${q.reference}`} onClose={onClose}>
      <form onSubmit={send} className="space-y-3">
        {err && <div className="p-2 bg-rose-50 text-rose-700 rounded text-sm">{err}</div>}
        <div>
          <label className="label">To (comma or space separated)</label>
          <input className="input" required value={to} onChange={(e) => setTo(e.target.value)}
                 placeholder="client@example.com" />
        </div>
        <div>
          <label className="label">CC</label>
          <input className="input" value={cc} onChange={(e) => setCc(e.target.value)}
                 placeholder="colleague@starktechnology.net" />
        </div>
        <div>
          <label className="label">Subject</label>
          <input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} />
        </div>
        <div>
          <label className="label">Body (HTML)</label>
          <textarea className="input font-mono text-xs" rows="12"
                    value={body} onChange={(e) => setBody(e.target.value)} />
        </div>
        <div className="text-xs text-slate-500">
          The quotation Word file will be attached automatically.
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? "Sending…" : "Send Email"}</button>
        </div>
      </form>
    </ModalWide>
  );
}


function ModalWide({ title, children, onClose }) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="card w-full max-w-2xl p-5 max-h-[90vh] overflow-auto" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-lg font-semibold text-slate-800">{title}</h3>
          <button className="text-slate-400 hover:text-slate-600" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}


const emptyRow = () => ({
  item: "", part_number: "", description: "", qty: 1, supplier: "",
  unit_cost: 0, unit_price: 0, vat_status: "exclusive", notes: "",
});

const DEFAULT_COLS = [
  { key: "item",        label: "ITEM",                   type: "text",   required: true,  width: 160 },
  { key: "part_number", label: "Part Number",            type: "text",   required: false, width: 140 },
  { key: "description", label: "Description",            type: "text",   required: true,  width: 320 },
  { key: "qty",         label: "QTY",                    type: "number", required: true,  width: 70 },
  { key: "unit_cost",   label: "Unit Price (Our Cost)",  type: "money",  required: true,  width: 150 },
  { key: "unit_price",  label: "Unit Price (End User)",  type: "money",  required: true,  width: 160 },
  { key: "vat_status",  label: "VAT Status",             type: "vat",    required: true,  width: 130 },
  { key: "supplier",    label: "Supplier Name",          type: "text",   required: true,  width: 180 },
  { key: "notes",       label: "Notes",                  type: "text",   required: false, width: 180 },
];
