import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { Plus, Trash2, Save, Upload } from "lucide-react";

export default function Admin() {
  const [tab, setTab] = useState("terms");
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Admin Settings</h1>
        <p className="text-slate-500">Customize choices, BOM columns, email templates, users and more.</p>
      </div>

      <div className="card">
        <div className="border-b border-slate-200 flex gap-1 p-1">
          {TABS.map(t => (
            <button key={t.key}
                    onClick={() => setTab(t.key)}
                    className={`px-4 py-2 rounded-md text-sm font-medium transition ${
                      tab === t.key ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
              {t.label}
            </button>
          ))}
        </div>
        <div className="p-5">
          {tab === "terms"    && <TermsTab />}
          {tab === "bom"      && <BOMColumnsTab />}
          {tab === "email"    && <EmailTab />}
          {tab === "template" && <TemplateTab />}
          {tab === "users"    && <UsersTab />}
        </div>
      </div>
    </div>
  );
}

const TABS = [
  { key: "terms",    label: "Terms Choices" },
  { key: "bom",      label: "BOM Columns" },
  { key: "email",    label: "Email Template" },
  { key: "template", label: "Quotation Template" },
  { key: "users",    label: "Users" },
];


function TermsTab() {
  const [choices, setChoices] = useState(null);
  const [msg, setMsg] = useState("");

  useEffect(() => { api.get("/quotations/terms-choices").then(r => setChoices(r.data)); }, []);
  if (!choices) return <div>Loading…</div>;

  const update = (key, idx, val) => {
    const arr = [...choices[key]]; arr[idx] = val;
    setChoices({ ...choices, [key]: arr });
  };
  const addItem = (key) => setChoices({ ...choices, [key]: [...choices[key], ""] });
  const delItem = (key, idx) => setChoices({ ...choices, [key]: choices[key].filter((_, i) => i !== idx) });

  const save = async () => {
    try { await api.put("/admin/terms-choices", choices); setMsg("Saved ✓"); setTimeout(() => setMsg(""), 2000); }
    catch (e) { setMsg("Error: " + (e?.response?.data?.detail || "")); }
  };

  const SECTIONS = [
    ["payment_terms",     "Payment Terms"],
    ["currency_pricing",  "Currency & Pricing"],
    ["vat",               "VAT"],
    ["delivery_timeline", "Delivery / Timeline"],
    ["validity",          "Validity (days)"],
    ["warranty_support",  "Warranty / Support"],
  ];

  return (
    <div className="space-y-6">
      {SECTIONS.map(([key, label]) => (
        <div key={key}>
          <h3 className="font-semibold text-slate-700 mb-2">{label}</h3>
          <div className="space-y-2">
            {choices[key].map((v, i) => (
              <div key={i} className="flex items-center gap-2">
                <input className="input flex-1" value={v} onChange={(e) => update(key, i, e.target.value)} />
                <button className="text-rose-600" onClick={() => delItem(key, i)}><Trash2 size={16}/></button>
              </div>
            ))}
            <button className="btn-ghost text-sm" onClick={() => addItem(key)}><Plus size={14}/> Add option</button>
          </div>
        </div>
      ))}
      <div className="flex items-center gap-3">
        <button className="btn-primary" onClick={save}><Save size={16}/> Save changes</button>
        {msg && <span className="text-sm text-emerald-600">{msg}</span>}
      </div>
    </div>
  );
}


function BOMColumnsTab() {
  const [cols, setCols] = useState([]);
  const [msg, setMsg] = useState("");

  useEffect(() => { api.get("/bom/columns").then(r => setCols(r.data || [])); }, []);

  const upd = (i, k, v) => setCols(cols.map((c, j) => j === i ? { ...c, [k]: v } : c));
  const add = () => setCols([...cols, { key: "new_col", label: "New Column", type: "text", required: false, width: 150 }]);
  const del = (i) => setCols(cols.filter((_, j) => j !== i));

  const save = async () => {
    try { await api.put("/admin/bom-columns", { columns: cols }); setMsg("Saved ✓"); setTimeout(() => setMsg(""), 2000); }
    catch (e) { setMsg("Error: " + (e?.response?.data?.detail || "")); }
  };

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-50 text-left">
              <th className="px-2 py-2">Key</th><th className="px-2 py-2">Label</th>
              <th className="px-2 py-2">Type</th><th className="px-2 py-2">Required</th>
              <th className="px-2 py-2">Width</th><th></th>
            </tr>
          </thead>
          <tbody>
            {cols.map((c, i) => (
              <tr key={i} className="border-t border-slate-100">
                <td className="px-2 py-1"><input className="input !py-1" value={c.key} onChange={(e) => upd(i, "key", e.target.value)} /></td>
                <td className="px-2 py-1"><input className="input !py-1" value={c.label} onChange={(e) => upd(i, "label", e.target.value)} /></td>
                <td className="px-2 py-1">
                  <select className="input !py-1" value={c.type} onChange={(e) => upd(i, "type", e.target.value)}>
                    <option value="text">text</option>
                    <option value="number">number</option>
                    <option value="money">money</option>
                  </select>
                </td>
                <td className="px-2 py-1 text-center">
                  <input type="checkbox" checked={!!c.required} onChange={(e) => upd(i, "required", e.target.checked)} />
                </td>
                <td className="px-2 py-1">
                  <input type="number" className="input !py-1 w-24" value={c.width} onChange={(e) => upd(i, "width", Number(e.target.value))} />
                </td>
                <td className="px-2 py-1">
                  <button className="text-rose-600" onClick={() => del(i)}><Trash2 size={16}/></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center gap-3 mt-4">
        <button className="btn-ghost" onClick={add}><Plus size={16}/> Add column</button>
        <button className="btn-primary" onClick={save}><Save size={16}/> Save columns</button>
        {msg && <span className="text-sm text-emerald-600">{msg}</span>}
      </div>
      <div className="mt-4 text-xs text-slate-500">
        Note: removing or renaming columns affects new BOMs only. Keys <b>item</b>, <b>description</b>, <b>qty</b>, <b>unit_price</b> are used by the quotation generator — don't rename them.
      </div>
    </div>
  );
}


function EmailTab() {
  const [tpl, setTpl] = useState(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get("/admin/settings/email_template").then(r => setTpl(r.data.value))
       .catch(() => setTpl({ default_subject: "", default_body_html: "", signature_html: "" }));
  }, []);

  if (!tpl) return <div>Loading…</div>;

  const save = async () => {
    await api.put("/admin/email-template", tpl);
    setMsg("Saved ✓"); setTimeout(() => setMsg(""), 2000);
  };

  return (
    <div className="space-y-3">
      <div>
        <label className="label">Default subject (supports {"{reference}"}, {"{subject}"}, {"{attn_name}"})</label>
        <input className="input" value={tpl.default_subject || ""}
               onChange={(e) => setTpl({ ...tpl, default_subject: e.target.value })} />
      </div>
      <div>
        <label className="label">Default body (HTML)</label>
        <textarea className="input font-mono text-xs" rows="10" value={tpl.default_body_html || ""}
                  onChange={(e) => setTpl({ ...tpl, default_body_html: e.target.value })} />
      </div>
      <div>
        <label className="label">Signature (HTML)</label>
        <textarea className="input font-mono text-xs" rows="6" value={tpl.signature_html || ""}
                  onChange={(e) => setTpl({ ...tpl, signature_html: e.target.value })} />
      </div>
      <div className="flex items-center gap-3">
        <button className="btn-primary" onClick={save}><Save size={16}/> Save template</button>
        {msg && <span className="text-sm text-emerald-600">{msg}</span>}
      </div>
    </div>
  );
}


function TemplateTab() {
  const [msg, setMsg] = useState("");
  const upload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    try { await api.post("/admin/upload-quotation-template", fd);
          setMsg(`Uploaded: ${file.name}`); }
    catch (ex) { setMsg("Error: " + (ex?.response?.data?.detail || "")); }
    e.target.value = "";
  };
  return (
    <div className="space-y-3">
      <p className="text-slate-600 text-sm">
        Upload a new Word (.docx) template. The template must contain the same placeholder tokens
        (<code>[Client / Recipient Name]</code>, <code>[ST-XXXX-YYYY]</code>, etc.) — see the current template for reference.
      </p>
      <label className="btn-primary cursor-pointer w-fit">
        <Upload size={16}/> Choose .docx file
        <input type="file" accept=".docx" className="hidden" onChange={upload} />
      </label>
      {msg && <div className="text-sm text-emerald-600">{msg}</div>}
      <p className="text-xs text-slate-500">
        The previous template is automatically backed up to <code>quotation_template.bak.docx</code>.
      </p>
    </div>
  );
}


function UsersTab() {
  const [users, setUsers] = useState([]);
  const [showNew, setShowNew] = useState(false);
  const [msg, setMsg] = useState("");

  const load = () => api.get("/users").then(r => setUsers(r.data));
  useEffect(() => { load(); }, []);

  const update = async (u, patch) => {
    await api.patch(`/users/${u.id}`, patch);
    load();
  };
  const del = async (u) => {
    if (!confirm(`Delete user ${u.email}?`)) return;
    await api.delete(`/users/${u.id}`);
    load();
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-3">
        <div className="text-sm text-slate-500">{users.length} users</div>
        <button className="btn-primary" onClick={() => setShowNew(true)}><Plus size={16}/> New user</button>
      </div>
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-slate-50 text-left">
            <th className="px-2 py-2">Email</th><th className="px-2 py-2">Name</th>
            <th className="px-2 py-2">Role</th><th className="px-2 py-2">Active</th>
            <th className="px-2 py-2">M365</th><th></th>
          </tr>
        </thead>
        <tbody>
          {users.map(u => (
            <tr key={u.id} className="border-t border-slate-100">
              <td className="px-2 py-2 font-medium">{u.email}</td>
              <td className="px-2 py-2">{u.full_name}</td>
              <td className="px-2 py-2">
                <select className="input !py-1" value={u.role}
                        onChange={(e) => update(u, { role: e.target.value })}>
                  <option value="admin">admin</option>
                  <option value="procurement">procurement</option>
                  <option value="sales">sales</option>
                </select>
              </td>
              <td className="px-2 py-2">
                <input type="checkbox" checked={u.is_active}
                       onChange={(e) => update(u, { is_active: e.target.checked })} />
              </td>
              <td className="px-2 py-2">{u.is_m365 ? "Yes" : "No"}</td>
              <td className="px-2 py-2">
                <button className="text-rose-600" onClick={() => del(u)}><Trash2 size={16}/></button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {showNew && <NewUserModal onClose={() => setShowNew(false)} onCreated={() => { setShowNew(false); load(); }} />}
      {msg && <div className="mt-3 text-sm text-emerald-600">{msg}</div>}
    </div>
  );
}


function NewUserModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    email: "", full_name: "", role: "sales", password: "", is_m365: false,
  });
  const [err, setErr]   = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try { await api.post("/users", form); onCreated(); }
    catch (ex) { setErr(ex?.response?.data?.detail || "Failed to create"); }
    finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50" onClick={onClose}>
      <div className="card w-full max-w-md p-5" onClick={(e) => e.stopPropagation()}>
        <h3 className="text-lg font-semibold mb-3">Create user</h3>
        <form onSubmit={submit} className="space-y-3">
          {err && <div className="p-2 bg-rose-50 text-rose-700 rounded text-sm">{err}</div>}
          <div><label className="label">Email</label>
               <input className="input" type="email" required value={form.email}
                      onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Full name</label>
               <input className="input" value={form.full_name}
                      onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
          <div><label className="label">Role</label>
               <select className="input" value={form.role}
                       onChange={(e) => setForm({ ...form, role: e.target.value })}>
                 <option value="admin">admin</option>
                 <option value="procurement">procurement</option>
                 <option value="sales">sales</option>
               </select></div>
          <div className="flex items-center gap-2">
            <input type="checkbox" checked={form.is_m365}
                   onChange={(e) => setForm({ ...form, is_m365: e.target.checked })} />
            <span className="text-sm text-slate-700">M365 SSO user (password not required)</span>
          </div>
          {!form.is_m365 && (
            <div><label className="label">Password (min 8 chars)</label>
                 <input className="input" type="password" minLength="8" required={!form.is_m365}
                        value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
            <button className="btn-primary" disabled={busy}>{busy ? "Creating…" : "Create"}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
