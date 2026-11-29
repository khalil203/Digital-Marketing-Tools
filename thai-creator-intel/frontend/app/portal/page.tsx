"use client";
import { useEffect, useState } from "react";
import { api, type CreatorDetail, type Relationship } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { DataLabel, ErrorBox, Loading, REL_META, fmt, fmtDate, humanize, platformName } from "@/components/ui";

interface Mine { profile: CreatorDetail; relationships: Relationship[]; consents: { id: number; scope: string; date: string; expiry: string | null; withdrawn: string | null }[] }
const SCOPES: [string, string][] = [
  ["profile_listing_and_brand_matching", "List my professional profile and match me with brand campaigns"],
  ["share_followed_brands", "Share which brand accounts I follow (only if I connect my account)"],
  ["share_audience_insights", "Share my audience insights (only if I connect my account)"],
  ["contact_for_campaigns", "Contact me about campaigns on my business email"],
];

/** Creator self-service: see what is stored, manage consent, download data, delete profile (PDPA rights). */
export default function Portal() {
  const [data, setData] = useState<Mine | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<Mine>("/api/me/creator").then(setData).catch(setErr);
  useEffect(() => { load(); }, []);

  async function consent(scope: string, action: string) { try { await api("/api/me/consents", { method: "POST", body: JSON.stringify({ scope, action }) }); load(); } catch (x) { setErr(x); } }
  async function exportData() {
    const d = await api<Mine>("/api/me/creator/export");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }));
    a.download = "my-creator-data.json"; a.click();
  }
  async function del() {
    if (!confirm("Permanently delete your creator profile and all linked data? This cannot be undone.")) return;
    try { await api("/api/me/creator/delete", { method: "POST", body: JSON.stringify({ confirm: true }) }); setData(null); setErr(new Error("Your profile has been deleted.")); } catch (x) { setErr(x); }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">My creator profile</h1>
        {supabase && <button className="text-sm text-slate-500" onClick={async () => { await supabase!.auth.signOut(); location.href = "/login"; }}>Sign out</button>}</div>
      {err && !(err instanceof Error && err.message.includes("Claim your profile")) ? <ErrorBox error={err} /> : null}
      {err instanceof Error && err.message.includes("Claim your profile") && <ClaimByUsername onVerified={() => { setErr(null); load(); }} />}
      {!data && !err && <Loading />}
      {data && (<>
        <div className="card">
          <div className="flex items-center gap-2"><b>{data.profile.display_name || data.profile.name}</b><DataLabel label={data.profile.data_label} /></div>
          <div className="text-sm text-slate-500">{data.profile.category} · {data.profile.province}</div>
          <ul className="mt-2 text-sm">{data.profile.social_accounts.map((a) => <li key={a.id}>{platformName(a.platform)} @{a.username} — {fmt(a.follower_count)} followers (source: {a.provider_source})</li>)}</ul>
        </div>
        <div className="card">
          <h2 className="font-semibold">Brand relationships we have recorded</h2>
          <p className="text-xs text-slate-500">Each one has a public source. Tell us if anything is wrong.</p>
          <ul className="mt-2 space-y-1 text-sm">{data.relationships.length === 0 && <li className="text-slate-400">None.</li>}
            {data.relationships.map((r) => <li key={r.id}>{REL_META[r.relationship_type].label}: <b>{r.brand_name}</b> · {humanize(r.verification_status)} · <a className="text-indigo-600" href={r.evidence.source_url} target="_blank" rel="noopener noreferrer">source</a></li>)}</ul>
        </div>
        <div className="card">
          <h2 className="font-semibold">My consents</h2>
          <div className="mt-2 space-y-2">{SCOPES.map(([s, label]) => {
            const active = data.consents.find((c) => c.scope === s && !c.withdrawn);
            return (<div key={s} className="flex flex-wrap items-center justify-between gap-2 text-sm"><span>{label}{active && <span className="ml-2 text-xs text-slate-400">since {fmtDate(active.date)}, until {fmtDate(active.expiry)}</span>}</span>
              {active ? <button className="btn-ghost px-2 py-1 text-xs" onClick={() => consent(s, "withdraw")}>Withdraw</button> : <button className="btn px-2 py-1 text-xs" onClick={() => consent(s, "grant")}>Give consent</button>}</div>);
          })}</div>
        </div>
        <div className="card flex flex-wrap gap-2">
          <button className="btn-ghost" onClick={exportData}>⬇ Download all my data</button>
          <button className="btn-ghost text-rose-700" onClick={del}>Delete my profile</button>
        </div>
      </>)}
    </div>
  );
}

function ClaimByUsername({ onVerified }: { onVerified: () => void }) {
  const [platform, setPlatform] = useState("instagram");
  const [username, setUsername] = useState("");
  const [claim, setClaim] = useState<{ claim_id: number; verification_code: string; instructions: string } | null>(null);
  const [msg, setMsg] = useState(""); const [err, setErr] = useState<unknown>(null);
  return (
    <div className="card space-y-3">
      <h2 className="font-semibold">Claim your creator profile</h2>
      <p className="text-sm text-slate-600">Enter the account we list for you. You will prove it is yours by adding a short code to its public bio.</p>
      <ErrorBox error={err} />
      {!claim ? (
        <form className="flex flex-wrap gap-2" onSubmit={async (e) => { e.preventDefault(); setErr(null);
          try { setClaim(await api("/api/me/claim", { method: "POST", body: JSON.stringify({ platform, username }) })); } catch (x) { setErr(x); } }}>
          <select className="input w-auto" value={platform} onChange={(e) => setPlatform(e.target.value)}>{["instagram", "tiktok", "youtube", "facebook", "x"].map((p) => <option key={p} value={p}>{platformName(p)}</option>)}</select>
          <input className="input max-w-xs" required placeholder="@username" value={username} onChange={(e) => setUsername(e.target.value)} />
          <button className="btn">Find & claim</button>
        </form>
      ) : (
        <div className="space-y-2 text-sm">
          <div className="rounded bg-slate-100 p-2 font-mono text-lg font-bold">{claim.verification_code}</div>
          <p>{claim.instructions}</p>
          <button className="btn" onClick={async () => { try { const r = await api<{ status: string; message?: string }>(`/api/claims/${claim.claim_id}/check`, { method: "POST" }); if (r.status === "verified") onVerified(); else setMsg(r.message || r.status); } catch (x) { setErr(x); } }}>Check</button>
          {msg && <p className="text-xs text-slate-600">{msg}</p>}
        </div>
      )}
      <p className="text-xs text-slate-500">Not listed yet? <a href="/submit" className="text-indigo-600 underline">Submit your profile</a>.</p>
    </div>
  );
}
