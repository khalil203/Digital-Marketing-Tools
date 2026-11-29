"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, download } from "@/lib/api";
import { DataLabel, ErrorBox, Loading, TierBadge, fmt, humanize, platformName } from "@/components/ui";
import { CampaignForm, type Campaign } from "@/components/CampaignForm";

interface Factor { factor: string; points: number; max: number; explanation: string }
interface Match { creator_id: number; creator_name: string; username: string; category: string | null; province: string | null; followers: number;
  platforms: string[]; data_label: string; score: number; factors: Factor[]; tier: string | null; engagement_rate: number | null; shortlisted: boolean }
interface SL { id: number; creator_id: number; creator_name: string; followers: number; province: string; status: string; matching_score: number | null }

export default function CampaignDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [c, setC] = useState<Campaign | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);
  const [sl, setSl] = useState<SL[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const [edit, setEdit] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState("");

  const load = () => {
    api<Campaign>(`/api/campaigns/${id}`).then(setC).catch(setErr);
    api<{ items: Match[] }>(`/api/campaigns/${id}/matches?limit=50`).then((d) => setMatches(d.items)).catch(setErr);
    api<SL[]>(`/api/campaigns/${id}/shortlist`).then(setSl).catch(setErr);
  };
  useEffect(load, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function setStatus(creator_id: number, status: string) {
    try { await api(`/api/campaigns/${id}/shortlist`, { method: "POST", body: JSON.stringify({ creator_id, status }) }); load(); } catch (x) { setErr(x); }
  }
  async function dl(path: string, label: string, method = "GET") {
    setBusy(label); setErr(null);
    try { await download(path, { method }); } catch (x) { setErr(x); } finally { setBusy(""); }
  }
  async function outreach(creator_id: number) {
    try { await api("/api/outreach", { method: "POST", body: JSON.stringify({ creator_id, brand_id: c?.brand_id, campaign_id: Number(id) }) }); window.location.href = "/contacts?tab=outreach"; }
    catch (x) { setErr(x); }
  }

  if (!c) return err ? <ErrorBox error={err} /> : <Loading />;
  return (
    <div className="space-y-4">
      <Link href="/campaigns" className="text-sm text-indigo-600 hover:underline">← Campaigns</Link>
      <div className="card">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold">{c.campaign_name}</h1>
            <div className="text-sm text-slate-500">{c.brand_name || "No brand"} · {c.creator_category || "Any category"} · {c.location || "Nationwide"} ·
              {" "}{c.min_followers != null || c.max_followers != null ? `${fmt(c.min_followers ?? 0)}–${c.max_followers ? fmt(c.max_followers) : "∞"} followers` : "Any size"} ·
              {" "}{c.budget != null ? `฿${c.budget.toLocaleString()}` : "No budget"} · {(c.preferred_platforms || []).map(platformName).join(", ") || "Any platform"}</div>
            {c.campaign_objective && <p className="mt-1 text-sm text-slate-700">{c.campaign_objective}</p>}
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="btn-ghost" onClick={() => setEdit(!edit)}>{edit ? "Close" : "Edit"}</button>
            <button className="btn-ghost" disabled={!!busy} onClick={() => dl(`/api/campaigns/${id}/export?format=xlsx`, "xlsx")}>⬇ Excel</button>
            <button className="btn-ghost" disabled={!!busy} onClick={() => dl(`/api/campaigns/${id}/export?format=csv`, "csv")}>⬇ CSV</button>
            <button className="btn-ghost" disabled={!!busy} onClick={() => dl(`/api/campaigns/${id}/export?format=pdf`, "pdf")}>⬇ PDF report</button>
            <button className="btn" disabled={!!busy || sl.length === 0} onClick={() => dl(`/api/campaigns/${id}/proposal`, "proposal", "POST")}>{busy === "proposal" ? "Writing…" : "✦ Proposal PDF"}</button>
          </div>
        </div>
      </div>
      {edit && <CampaignForm initial={c} onSaved={() => { setEdit(false); load(); }} />}
      <ErrorBox error={err} />

      <div className="card">
        <h2 className="mb-2 font-semibold">Shortlist ({sl.length})</h2>
        {sl.length === 0 && <p className="text-sm text-slate-400">Add creators from the matches below.</p>}
        <div className="divide-y divide-slate-100">
          {sl.map((s) => (
            <div key={s.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
              <Link href={`/creators/${s.creator_id}`} className="font-medium hover:text-indigo-700">{s.creator_name}</Link>
              <span className="text-slate-500">{fmt(s.followers)} · {s.province}</span>
              <span className="rounded-full bg-indigo-50 px-2 text-xs font-semibold text-indigo-700">score {s.matching_score}</span>
              <select className="input w-auto py-1 text-xs" value={s.status} onChange={(e) => setStatus(s.creator_id, e.target.value)}>
                {["shortlisted", "contacted", "confirmed", "declined"].map((x) => <option key={x} value={x}>{humanize(x)}</option>)}
              </select>
              <button className="btn-ghost px-2 py-1 text-xs" onClick={() => outreach(s.creator_id)}>✉ Start outreach</button>
              <button className="ml-auto text-xs text-rose-600" onClick={() => setStatus(s.creator_id, "removed")}>Remove</button>
            </div>
          ))}
        </div>
      </div>

      <div className="card p-0">
        <div className="p-4 pb-2"><h2 className="font-semibold">Matching creators</h2>
          <p className="text-xs text-slate-500">Score out of 100 = category 25 · location 20 · followers 15 · engagement 15 · platform 10 · brand affinity 10 · budget 5. Tap a row to see why.</p></div>
        <div className="divide-y divide-slate-100">
          {matches.map((m) => (
            <div key={m.creator_id}>
              <div className="flex cursor-pointer flex-wrap items-center gap-3 px-4 py-2 hover:bg-slate-50" onClick={() => setOpen(open === m.creator_id ? null : m.creator_id)}>
                <div className="w-12 text-center text-lg font-bold tabular-nums text-indigo-700">{m.score}</div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 text-sm font-medium">{m.creator_name} <DataLabel label={m.data_label} /></div>
                  <div className="text-xs text-slate-500">{m.category || "—"} · {m.province || "—"} · {fmt(m.followers)} · {m.engagement_rate != null ? `${m.engagement_rate}%` : "—"} · {m.platforms.map(platformName).join(", ")}</div>
                </div>
                <TierBadge tier={m.tier} />
                {m.shortlisted ? <span className="text-xs text-emerald-700">✓ Shortlisted</span>
                  : <button className="btn-ghost px-2 py-1 text-xs" onClick={(e) => { e.stopPropagation(); setStatus(m.creator_id, "shortlisted"); }}>+ Shortlist</button>}
              </div>
              {open === m.creator_id && (
                <div className="bg-slate-50 px-4 py-2">
                  {m.factors.map((f) => (
                    <div key={f.factor} className="grid grid-cols-[7rem_4rem_1fr] gap-2 py-0.5 text-xs">
                      <span className="font-medium capitalize">{f.factor.replace("_", " ")}</span>
                      <span className="tabular-nums">{f.points} / {f.max}</span><span className="text-slate-600">{f.explanation}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
