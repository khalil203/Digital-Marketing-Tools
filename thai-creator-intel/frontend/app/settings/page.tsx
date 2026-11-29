"use client";
import { useEffect, useState } from "react";
import { api, type Category, type Tier } from "@/lib/api";
import { ErrorBox, PageHeader, fmtDate } from "@/components/ui";
import { BillingPanel, ClaimsPanel, JobsPanel, TeamPanel } from "@/components/AdminPanels";

interface Log { id: number; user_id: string; action: string; entity_type: string; entity_id: string; timestamp: string }

export default function SettingsPage() {
  const [tiers, setTiers] = useState<Tier[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [logs, setLogs] = useState<Log[]>([]);
  const [me, setMe] = useState<{ email: string; role: string } | null>(null);
  const [newCat, setNewCat] = useState({ name: "", kind: "brand" });
  const [msg, setMsg] = useState(""); const [err, setErr] = useState<unknown>(null);

  const load = () => {
    api<{ tiers: Tier[] }>("/api/settings/tiers").then((d) => setTiers(d.tiers)).catch(setErr);
    api<Category[]>("/api/categories").then(setCats).catch(setErr);
    api<Log[]>("/api/audit-logs?limit=20").then(setLogs).catch(() => {});
    api<{ email: string; role: string }>("/api/me").then(setMe).catch(() => {});
  };
  useEffect(load, []);

  const editTier = (i: number, k: "label" | "max", v: string) => {
    const next = tiers.map((t) => ({ ...t }));
    if (k === "label") next[i].label = v;
    else { next[i].max = v === "" ? null : Number(v); if (next[i + 1]) next[i + 1].min = (next[i].max || 0) + 1; }
    setTiers(next);
  };

  async function saveTiers() {
    setErr(null); setMsg("");
    try { const d = await api<{ tiers: Tier[] }>("/api/settings/tiers", { method: "PUT", body: JSON.stringify(tiers) }); setTiers(d.tiers); setMsg("Tier thresholds saved — every creator's tier updated instantly."); load(); } catch (x) { setErr(x); }
  }
  async function addCat(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    try { await api("/api/categories", { method: "POST", body: JSON.stringify(newCat) }); setNewCat({ ...newCat, name: "" }); load(); } catch (x) { setErr(x); }
  }

  return (
    <div className="space-y-4">
      <PageHeader title="Settings" subtitle={me ? `Signed in as ${me.email} (${me.role.replace("_", " ")})` : undefined} />
      <ErrorBox error={err} />
      {msg && <div className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{msg}</div>}

      <TeamPanel />
      <BillingPanel />
      <JobsPanel />
      <ClaimsPanel />

      <div className="card max-w-3xl">
        <h2 className="font-semibold">Follower tier thresholds</h2>
        <p className="mb-3 text-xs text-slate-500">Tiers are calculated from the stored follower count, never saved, so changes apply to every creator immediately. The next tier always starts one above the previous maximum.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[28rem]">
          <thead><tr><th>Tier</th><th>Label</th><th>From</th><th>To (empty = no limit)</th></tr></thead>
          <tbody>
            {tiers.map((t, i) => (
              <tr key={t.tier}>
                <td className="font-mono text-xs">{t.tier}</td>
                <td><input className="input" value={t.label} onChange={(e) => editTier(i, "label", e.target.value)} /></td>
                <td className="tabular-nums">{t.min.toLocaleString()}</td>
                <td><input className="input" type="number" value={t.max ?? ""} disabled={i === tiers.length - 1} onChange={(e) => editTier(i, "max", e.target.value)} /></td>
              </tr>
            ))}
          </tbody>
        </table></div>
        <button className="btn mt-3" onClick={saveTiers}>Save thresholds</button>
      </div>

      <div className="card max-w-3xl">
        <h2 className="font-semibold">Categories</h2>
        <form onSubmit={addCat} className="my-3 flex flex-wrap gap-2">
          <input className="input max-w-xs" required placeholder="New category name" value={newCat.name} onChange={(e) => setNewCat({ ...newCat, name: e.target.value })} />
          <select className="input max-w-[10rem]" value={newCat.kind} onChange={(e) => setNewCat({ ...newCat, kind: e.target.value })}><option value="brand">Brand</option><option value="creator">Creator</option></select>
          <button className="btn">Add</button>
        </form>
        {(["brand", "creator"] as const).map((k) => (
          <div key={k} className="mb-2"><div className="label capitalize">{k} categories</div>
            <div className="flex flex-wrap gap-1">{cats.filter((c) => c.kind === k).map((c) => <span key={c.id} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">{c.name}</span>)}</div>
          </div>
        ))}
      </div>

      <div className="card max-w-3xl">
        <h2 className="mb-2 font-semibold">Recent audit log</h2>
        <table className="w-full"><tbody className="divide-y divide-slate-100">
          {logs.length === 0 && <tr><td className="text-slate-400">No changes recorded yet.</td></tr>}
          {logs.map((l) => <tr key={l.id}><td className="text-xs text-slate-500">{fmtDate(l.timestamp)}</td><td className="text-xs">{l.user_id}</td><td className="text-xs font-medium">{l.action}</td><td className="text-xs">{l.entity_type} #{l.entity_id}</td></tr>)}
        </tbody></table>
      </div>
    </div>
  );
}
