"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ErrorBox, fmtDate, humanize } from "./ui";

const ROLES = ["super_admin", "researcher", "marketing_manager", "viewer", "creator"];

export function TeamPanel() {
  const [t, setT] = useState<{ users: { id: string; email: string; role: string; is_active: boolean }[]; invitations: { id: number; email: string; role: string }[]; seat_limit: number | null } | null>(null);
  const [f, setF] = useState({ email: "", role: "researcher" });
  const [err, setErr] = useState<unknown>(null); const [msg, setMsg] = useState("");
  const load = () => api<NonNullable<typeof t>>("/api/team").then(setT).catch(setErr);
  useEffect(() => { load(); }, []);
  const call = async (path: string, method: string, body?: object) => { setErr(null); try { const r = await api<{ next_step?: string }>(path, { method, body: body ? JSON.stringify(body) : undefined }); if (r?.next_step) setMsg(r.next_step); load(); } catch (x) { setErr(x); } };
  return (
    <div className="card max-w-3xl">
      <h2 className="font-semibold">Team</h2>
      <p className="mb-2 text-xs text-slate-500">Invite teammates by email. When they sign up / sign in with that email, they get the role automatically.{t?.seat_limit ? ` Plan seats: ${t.seat_limit}.` : ""}</p>
      <ErrorBox error={err} />{msg && <p className="mb-2 rounded bg-emerald-50 p-2 text-xs text-emerald-800">{msg}</p>}
      <form className="mb-3 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); call("/api/team/invitations", "POST", f); setF({ ...f, email: "" }); }}>
        <input className="input max-w-xs" type="email" required placeholder="teammate@company.com" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <select className="input w-auto" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{humanize(r)}</option>)}</select>
        <button className="btn">Invite</button>
      </form>
      <table className="w-full"><tbody className="divide-y divide-slate-100">
        {t?.users.map((u) => (
          <tr key={u.id}><td className="text-sm">{u.email}</td>
            <td><select className="input w-auto py-1 text-xs" value={u.role} onChange={(e) => call(`/api/team/users/${u.id}`, "PATCH", { role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{humanize(r)}</option>)}</select></td>
            <td><button className="text-xs text-slate-500" onClick={() => call(`/api/team/users/${u.id}`, "PATCH", { is_active: !u.is_active })}>{u.is_active ? "Deactivate" : "Reactivate"}</button></td></tr>))}
        {t?.invitations.map((i) => (
          <tr key={`i${i.id}`}><td className="text-sm text-slate-500">{i.email} <span className="text-xs">(invited)</span></td><td className="text-xs">{humanize(i.role)}</td>
            <td><button className="text-xs text-rose-600" onClick={() => call(`/api/team/invitations/${i.id}`, "DELETE")}>Cancel</button></td></tr>))}
        {t && t.users.length === 0 && t.invitations.length === 0 && <tr><td className="text-sm text-slate-400">In local development mode you are the automatic Super Admin.</td></tr>}
      </tbody></table>
    </div>
  );
}

interface Billing { current_plan: string; enforced: boolean; period: string; usage: Record<string, number>; limits: Record<string, number | null>;
  plans: { code: string; name: string; monthly_price_thb: number; limits: Record<string, number | null> }[]; note: string }

export function BillingPanel() {
  const [b, setB] = useState<Billing | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<Billing>("/api/billing").then(setB).catch(setErr);
  useEffect(() => { load(); }, []);
  if (!b) return <ErrorBox error={err} />;
  return (
    <div className="card max-w-3xl">
      <h2 className="font-semibold">Plan & usage <span className="text-xs font-normal text-slate-500">({b.period})</span></h2>
      <p className="mb-2 text-xs text-slate-500">{b.note} Limits are {b.enforced ? "enforced" : "not enforced (BILLING_ENFORCED=false)"}.</p>
      <ErrorBox error={err} />
      <div className="mb-3 grid gap-2 sm:grid-cols-4">{Object.entries(b.limits).map(([k, lim]) => (
        <div key={k} className="rounded-lg bg-slate-50 p-2 text-xs"><div className="text-slate-500">{humanize(k)}</div><b className="text-base">{b.usage[k] || 0}</b> / {lim ?? "∞"}</div>))}</div>
      <div className="grid gap-2 sm:grid-cols-3">{b.plans.map((p) => (
        <button key={p.code} onClick={async () => { try { await api("/api/billing/plan", { method: "PUT", body: JSON.stringify({ code: p.code }) }); load(); } catch (x) { setErr(x); } }}
          className={`rounded-lg border p-3 text-left text-sm ${b.current_plan === p.code ? "border-indigo-500 bg-indigo-50" : "border-slate-200"}`}>
          <b>{p.name}</b> <span className="text-slate-500">฿{p.monthly_price_thb.toLocaleString()}/mo</span>
          <ul className="mt-1 text-xs text-slate-500">{Object.entries(p.limits).map(([k, v]) => <li key={k}>{humanize(k)}: {v ?? "unlimited"}</li>)}</ul>
        </button>))}</div>
    </div>
  );
}

export function JobsPanel() {
  const [runs, setRuns] = useState<{ id: number; status: string; started_at: string; summary: Record<string, number> | null }[]>([]);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<unknown>(null);
  const load = () => api<typeof runs>("/api/jobs/runs").then(setRuns).catch(() => {});
  useEffect(() => { load(); }, []);
  return (
    <div className="card max-w-3xl">
      <h2 className="font-semibold">Data refresh & retention</h2>
      <p className="mb-2 text-xs text-slate-500">Runs daily on the server (Render cron). Re-syncs accounts from approved official APIs, expires unverified relationships after the retention period, purges rejected submissions/findings after 90 days and treats expired consents as withdrawn.</p>
      <ErrorBox error={err} />
      <button className="btn-ghost" disabled={busy} onClick={async () => { setBusy(true); try { await api("/api/jobs/run", { method: "POST" }); load(); } catch (x) { setErr(x); } finally { setBusy(false); } }}>{busy ? "Running…" : "Run now"}</button>
      <ul className="mt-2 space-y-1 text-xs">{runs.map((r) => <li key={r.id}>{fmtDate(r.started_at)} · {r.status} · {r.summary ? Object.entries(r.summary).map(([k, v]) => `${humanize(k)} ${v}`).join(" · ") : ""}</li>)}</ul>
    </div>
  );
}

export function ClaimsPanel() {
  const [items, setItems] = useState<{ id: number; creator_id: number; user_email: string; platform: string; username: string; profile_url: string | null; verification_code: string }[]>([]);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<typeof items>("/api/claims").then(setItems).catch(() => {});
  useEffect(() => { load(); }, []);
  return (
    <div className="card max-w-3xl">
      <h2 className="font-semibold">Profile claims</h2>
      <p className="mb-2 text-xs text-slate-500">Open the account and check that the code is in its public bio before approving.</p>
      <ErrorBox error={err} />
      {items.length === 0 && <p className="text-sm text-slate-400">No pending claims.</p>}
      {items.map((c) => (
        <div key={c.id} className="flex flex-wrap items-center gap-2 py-1 text-sm">
          <span>{c.user_email}</span><span className="text-slate-400">→</span>
          <a className="text-indigo-600" href={c.profile_url || "#"} target="_blank" rel="noopener noreferrer">{c.platform} @{c.username}</a>
          <code className="rounded bg-slate-100 px-1">{c.verification_code}</code>
          <button className="btn-ghost px-2 py-0.5 text-xs" onClick={async () => { try { await api(`/api/claims/${c.id}/approve`, { method: "POST" }); load(); } catch (x) { setErr(x); } }}>Approve</button>
        </div>))}
    </div>
  );
}
