"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { api, qs } from "@/lib/api";
import { ErrorBox, Loading, PageHeader, Status, fmtDate, humanize } from "@/components/ui";

interface Contact { kind: string; owner_id: number; owner_name: string; id: number; contact_type: string; contact_value: string;
  department: string | null; source_url: string; verification_status: string; last_verified_at: string | null }
interface Out { id: number; creator_id: number | null; brand_id: number | null; campaign_id: number | null; creator_name: string | null; brand_name: string | null;
  campaign_name: string | null; contact_channel: string | null; status: string; subject: string | null; message_draft: string | null; human_reviewed: boolean;
  follow_up_date: string | null; internal_notes: string | null; contacted_at: string | null }

const STATUSES = ["not_contacted", "draft_prepared", "contacted", "replied", "interested", "negotiating", "confirmed", "declined"];

function Inner() {
  const params = useSearchParams();
  const [tab, setTab] = useState(params.get("tab") === "outreach" ? "outreach" : "contacts");
  return (
    <div>
      <PageHeader title="Contact Database" subtitle="Public business contacts and the outreach pipeline — every message is reviewed by a person and sent by you" />
      <div className="mb-4 flex gap-1 border-b border-slate-200">
        {[["contacts", "Contacts"], ["outreach", "Outreach CRM"]].map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === k ? "border-indigo-600 font-semibold text-indigo-700" : "border-transparent text-slate-500"}`}>{l}</button>)}
      </div>
      {tab === "contacts" ? <Contacts /> : <Outreach />}
    </div>
  );
}

function Contacts() {
  const [q, setQ] = useState(""); const [kind, setKind] = useState("all"); const [ver, setVer] = useState("");
  const [data, setData] = useState<{ items: Contact[]; total: number } | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<{ items: Contact[]; total: number }>(`/api/contacts${qs({ q, kind, verification_status: ver })}`).then(setData).catch(setErr);
  useEffect(() => { load(); }, [q, kind, ver]); // eslint-disable-line react-hooks/exhaustive-deps
  async function verify(c: Contact, status: string) {
    try { await api(`/api/contacts/${c.kind}/${c.id}/verify`, { method: "POST", body: JSON.stringify({ verification_status: status }) }); load(); } catch (x) { setErr(x); }
  }
  return (
    <>
      <div className="card mb-4 grid gap-3 sm:grid-cols-3">
        <div><label className="label">Search</label><input className="input" placeholder="Name or contact" onKeyDown={(e) => e.key === "Enter" && setQ((e.target as HTMLInputElement).value)} onBlur={(e) => setQ(e.target.value)} /></div>
        <div><label className="label">Type</label><select className="input" value={kind} onChange={(e) => setKind(e.target.value)}><option value="all">Creators & brands</option><option value="creator">Creators</option><option value="brand">Brands</option></select></div>
        <div><label className="label">Verification</label><select className="input" value={ver} onChange={(e) => setVer(e.target.value)}><option value="">Any</option>{["verified", "unverified", "needs_review", "invalid"].map((v) => <option key={v} value={v}>{humanize(v)}</option>)}</select></div>
      </div>
      <ErrorBox error={err} />
      {!data ? <Loading /> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full"><thead className="border-b border-slate-100 bg-slate-50"><tr><th>Owner</th><th>Type</th><th>Contact</th><th>Status</th><th>Verified</th><th>Source</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((c) => (
                <tr key={`${c.kind}-${c.id}`}>
                  <td><Link href={`/${c.kind === "creator" ? "creators" : "brands"}/${c.owner_id}`} className="font-medium hover:text-indigo-700">{c.owner_name}</Link><div className="text-xs capitalize text-slate-400">{c.kind}{c.department ? ` · ${c.department}` : ""}</div></td>
                  <td className="text-xs">{humanize(c.contact_type)}</td><td className="font-mono text-xs">{c.contact_value}</td>
                  <td><Status status={c.verification_status} /></td><td className="text-xs text-slate-500">{fmtDate(c.last_verified_at)}</td>
                  <td><a href={c.source_url} target="_blank" rel="noopener noreferrer nofollow" className="text-xs text-indigo-600">source ↗</a></td>
                  <td className="whitespace-nowrap"><button className="text-xs text-emerald-700" onClick={() => verify(c, "verified")}>✓ Verified</button> · <button className="text-xs text-rose-700" onClick={() => verify(c, "invalid")}>Invalid</button></td>
                </tr>))}
            </tbody></table>
          <div className="px-3 py-2 text-sm text-slate-500">{data.total} contacts · business channels only</div>
        </div>
      )}
    </>
  );
}

function Outreach() {
  const [data, setData] = useState<{ items: Out[]; counts: Record<string, number> } | null>(null);
  const [sel, setSel] = useState<Out | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<{ items: Out[]; counts: Record<string, number> }>("/api/outreach").then((d) => { setData(d); if (sel) setSel(d.items.find((x) => x.id === sel.id) || null); }).catch(setErr);
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  if (!data) return err ? <ErrorBox error={err} /> : <Loading />;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
      <div>
        <div className="mb-3 flex flex-wrap gap-1">{STATUSES.map((s) => <span key={s} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">{humanize(s)} <b>{data.counts[s] || 0}</b></span>)}</div>
        {data.items.length === 0 && <div className="card text-sm text-slate-400">No outreach yet. Start one from a campaign shortlist.</div>}
        <div className="space-y-2">{data.items.map((o) => (
          <button key={o.id} onClick={() => setSel(o)} className={`card block w-full text-left ${sel?.id === o.id ? "border-indigo-400" : ""}`}>
            <div className="flex items-center justify-between gap-2 text-sm"><b>{o.creator_name || "—"}</b><Status status={o.status === "confirmed" ? "confirmed" : o.status === "declined" ? "rejected" : ["contacted", "replied", "interested", "negotiating"].includes(o.status) ? "high_confidence" : "unverified"} /></div>
            <div className="text-xs text-slate-500">{o.brand_name} {o.campaign_name ? `· ${o.campaign_name}` : ""} · {humanize(o.status)}{o.follow_up_date ? ` · follow up ${fmtDate(o.follow_up_date)}` : ""}</div>
          </button>))}</div>
      </div>
      {sel && <OutreachEditor o={sel} onChange={load} />}
    </div>
  );
}

function OutreachEditor({ o, onChange }: { o: Out; onChange: () => void }) {
  const [subject, setSubject] = useState(o.subject || "");
  const [body, setBody] = useState(o.message_draft || "");
  const [notes, setNotes] = useState(o.internal_notes || "");
  const [follow, setFollow] = useState(o.follow_up_date || "");
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setSubject(o.subject || ""); setBody(o.message_draft || ""); setNotes(o.internal_notes || ""); setFollow(o.follow_up_date || ""); }, [o]);
  const patch = async (data: object) => { setErr(null); try { await api(`/api/outreach/${o.id}`, { method: "PATCH", body: JSON.stringify(data) }); onChange(); } catch (x) { setErr(x); } };
  const draft = async () => { setBusy(true); setErr(null); try { await api(`/api/outreach/${o.id}/ai-draft`, { method: "POST" }); onChange(); } catch (x) { setErr(x); } finally { setBusy(false); } };
  return (
    <div className="card space-y-3">
      <div className="flex items-center justify-between"><h2 className="font-semibold">{o.creator_name} × {o.brand_name}</h2>
        <button className="text-xs text-rose-600" onClick={async () => { await api(`/api/outreach/${o.id}`, { method: "DELETE" }); onChange(); }}>Delete</button></div>
      <ErrorBox error={err} />
      <div className="flex flex-wrap gap-2"><button className="btn-ghost" onClick={draft} disabled={busy}>{busy ? "Drafting…" : "✦ AI draft"}</button>
        <a className="btn-ghost" href={`mailto:?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`} onClick={(e) => { if (!o.human_reviewed) { e.preventDefault(); alert("Approve the draft first."); } }}>Open in my email</a>
        <button className="btn-ghost" onClick={() => navigator.clipboard.writeText(`${subject}\n\n${body}`)}>Copy</button></div>
      <div><label className="label">Subject</label><input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} /></div>
      <div><label className="label">Message draft</label><textarea className="input" rows={9} value={body} onChange={(e) => setBody(e.target.value)} /></div>
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn-ghost" onClick={() => patch({ subject, message_draft: body })}>Save draft</button>
        {o.human_reviewed ? <span className="text-sm text-emerald-700">✓ Reviewed by a person</span>
          : <button className="btn" disabled={!body} onClick={() => patch({ human_reviewed: true })}>I reviewed this — approve</button>}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div><label className="label">Status</label><select className="input" value={o.status} onChange={(e) => patch({ status: e.target.value })}>{STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></div>
        <div><label className="label">Follow-up date</label><input className="input" type="date" value={follow} onChange={(e) => setFollow(e.target.value)} onBlur={() => patch({ follow_up_date: follow || null })} /></div>
      </div>
      <div><label className="label">Internal notes</label><textarea className="input" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => patch({ internal_notes: notes })} /></div>
      <p className="text-xs text-slate-500">The platform never sends messages or Instagram DMs. Send it yourself from your email or official business account, then set the status to “Contacted”.</p>
    </div>
  );
}

export default function ContactsPage() { return <Suspense fallback={<Loading />}><Inner /></Suspense>; }
