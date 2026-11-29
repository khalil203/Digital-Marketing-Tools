"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, type CreatorDetail, type Page, type RelType, type Relationship } from "@/lib/api";
import RelationshipCard from "@/components/RelationshipCard";
import { AffinityPanel, AiPanel, NotesPanel, SaveToList, ClaimPanel, ScanPanel } from "@/components/CreatorPanels";
import { Avatar, DataLabel, SocialLinks, ErrorBox, Loading, REL_META, Status, TierBadge, fmt, fmtDate, humanize, platformName } from "@/components/ui";

const TABS: RelType[] = ["follows", "collaborated", "wishlist", "mentioned"];

export default function CreatorPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [c, setC] = useState<CreatorDetail | null>(null);
  const [rels, setRels] = useState<Relationship[]>([]);
  const [tab, setTab] = useState<RelType>("collaborated");
  const [err, setErr] = useState<unknown>(null);

  const load = () => {
    api<CreatorDetail>(`/api/creators/${id}`).then(setC).catch(setErr);
    api<Page<Relationship>>(`/api/relationships?creator_id=${id}&page_size=200`).then((d) => setRels(d.items)).catch(setErr);
  };
  useEffect(load, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (err) return <ErrorBox error={err} />;
  if (!c) return <Loading />;
  const latest = c.metrics[0];
  const shown = rels.filter((r) => r.relationship_type === tab);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link href="/creators" className="text-sm text-indigo-600 hover:underline">← Creator Database</Link>
        <SaveToList creatorId={c.id} />
      </div>

      {/* Profile overview */}
      <div className="card flex flex-wrap items-start gap-4">
        <Avatar name={c.name} url={c.profile_picture_url} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold">{c.display_name || c.name}</h1>
            <DataLabel label={c.data_label} /><TierBadge tier={c.tier} />
          </div>
          <div className="text-sm text-slate-500">@{c.username} · {c.category || "No category"} · {[...new Set([c.city, c.province, c.region].filter(Boolean))].join(", ") || "Location unknown"} · Language: {c.language || "—"}</div>
          <div className="mt-2"><SocialLinks big name={c.display_name || c.name} socials={c.social_accounts.map((a) => ({ platform: a.platform, username: a.username, url: a.profile_url, followers: a.follower_count }))} /></div>
          {c.biography && <p className="mt-2 text-sm text-slate-700">{c.biography}</p>}
          {c.nationality && <p className="mt-1 text-xs text-slate-500">Nationality: {c.nationality} (source: {c.nationality_source})</p>}
        </div>
        <div className="grid w-full grid-cols-3 gap-2 text-center sm:w-auto">
          <Kpi label="Followers (max)" value={fmt(c.followers)} />
          <Kpi label="Engagement" value={c.engagement_rate != null ? `${c.engagement_rate}%` : "—"} />
          <Kpi label="Brand links" value={String(c.relationship_counts.total)} />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* Social accounts */}
        <div className="card lg:col-span-2">
          <h2 className="mb-2 font-semibold">Social accounts</h2>
          <p className="mb-2 text-xs text-slate-500">Each platform is a separate record — usernames are never assumed to match across platforms.</p>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead><tr><th>Platform</th><th>Username</th><th className="text-right">Followers</th><th className="text-right">Following (count)</th><th>Source</th><th>Synced</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {c.social_accounts.map((a) => (
                  <tr key={a.id}>
                    <td>{platformName(a.platform)} {a.is_primary && <span className="text-[10px] text-indigo-600">PRIMARY</span>}</td>
                    <td>{a.profile_url ? <a href={a.profile_url} target="_blank" rel="noopener noreferrer nofollow" className="text-indigo-600 hover:underline">@{a.username}</a> : `@${a.username}`}</td>
                    <td className="text-right tabular-nums">{fmt(a.follower_count)}</td>
                    <td className="text-right tabular-nums text-slate-500">{fmt(a.following_count)}</td>
                    <td className="text-xs">{a.provider_source || "—"} <DataLabel label={a.data_label} /></td>
                    <td className="text-xs text-slate-500">{fmtDate(a.last_synced_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Performance */}
        <div className="card">
          <h2 className="mb-2 font-semibold">Performance</h2>
          {!latest ? <p className="text-sm text-slate-400">No metrics recorded yet.</p> : (
            <dl className="grid grid-cols-2 gap-2 text-sm">
              <Dt k="Avg likes" v={fmt(latest.average_likes)} /><Dt k="Avg comments" v={fmt(latest.average_comments)} />
              <Dt k="Avg views" v={fmt(latest.average_views)} /><Dt k="Posts / week" v={latest.posts_per_week ?? "—"} />
              <Dt k="Est. reach" v={<>{fmt(latest.estimated_reach)} <span className="text-[10px] font-bold text-sky-700">ESTIMATED</span></>} />
              <Dt k="Recorded" v={fmtDate(latest.recorded_at)} />
              <div className="col-span-2 text-xs text-slate-500">Source: {latest.data_source} · <DataLabel label={latest.data_label} /> · {c.metrics.length} snapshot(s) in history</div>
            </dl>
          )}
        </div>
      </div>

      <ScanPanel creatorId={c.id} onDone={load} />

      {/* Brand relationships */}
      <div className="card">
        <h2 className="mb-3 font-semibold">Brand relationships</h2>
        <div className="mb-3 flex flex-wrap gap-1 border-b border-slate-100">
          {TABS.map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === t ? "border-indigo-600 font-semibold text-indigo-700" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
              {REL_META[t].label} <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-xs">{rels.filter((r) => r.relationship_type === t).length}</span>
            </button>
          ))}
        </div>
        <p className="mb-3 text-xs text-slate-500">{REL_META[tab].help}</p>
        <div className="space-y-2">
          {shown.length === 0 && <p className="py-4 text-center text-sm text-slate-400">No {REL_META[tab].label.toLowerCase()} recorded.</p>}
          {shown.map((r) => <RelationshipCard key={r.id} r={r} onChange={(u) => setRels(rels.map((x) => (x.id === u.id ? u : x)))} />)}
        </div>
        <Link href={`/relationships?creator_id=${c.id}#add`} className="btn-ghost mt-3">+ Record a relationship with evidence</Link>
      </div>

      <AffinityPanel creatorId={c.id} />

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Business contacts */}
        <div className="card">
          <h2 className="mb-2 font-semibold">Public business contacts</h2>
          {c.contacts.length === 0 && <p className="text-sm text-slate-400">No public business contact recorded.</p>}
          <ul className="space-y-2">
            {c.contacts.map((x) => (
              <li key={x.id} className="text-sm">
                <div className="flex flex-wrap items-center gap-2"><span className="text-xs text-slate-500">{humanize(x.contact_type)}</span><span className="font-medium">{x.contact_value}</span><Status status={x.verification_status} /></div>
                <a href={x.source_url} target="_blank" rel="noopener noreferrer nofollow" className="text-xs text-indigo-600 hover:underline">Source ↗</a>
                <span className="ml-2 text-xs text-slate-400">verified {fmtDate(x.last_verified_at)}</span>
              </li>
            ))}
          </ul>
          <ContactForm creatorId={c.id} onSaved={load} />
        </div>

        <AiPanel creatorId={c.id} />
        <NotesPanel creatorId={c.id} />
        <ClaimPanel creatorId={c.id} accounts={c.social_accounts} />
      </div>
    </div>
  );
}

function Kpi({ label, value }: { label: string; value: string }) {
  return <div className="rounded-lg bg-slate-50 px-3 py-2"><div className="text-lg font-bold tabular-nums">{value}</div><div className="text-[11px] text-slate-500">{label}</div></div>;
}
function Dt({ k, v }: { k: string; v: React.ReactNode }) {
  return <div><dt className="text-xs text-slate-500">{k}</dt><dd className="font-medium tabular-nums">{v}</dd></div>;
}

function ContactForm({ creatorId, onSaved }: { creatorId: number; onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ contact_type: "business_email", contact_value: "", source_url: "", verification_status: "unverified" });
  const [err, setErr] = useState<unknown>(null);
  if (!open) return <button className="btn-ghost mt-3" onClick={() => setOpen(true)}>+ Add public business contact</button>;
  return (
    <form className="mt-3 space-y-2 rounded-lg bg-slate-50 p-3" onSubmit={async (e) => {
      e.preventDefault(); setErr(null);
      try { await api(`/api/creators/${creatorId}/contacts`, { method: "POST", body: JSON.stringify(f) }); setOpen(false); onSaved(); } catch (x) { setErr(x); }
    }}>
      <ErrorBox error={err} />
      <select className="input" value={f.contact_type} onChange={(e) => setF({ ...f, contact_type: e.target.value })}>
        {["business_email", "business_phone", "website", "contact_form", "agency", "management", "business_inquiry", "line_official_account"].map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
      </select>
      <input className="input" required placeholder="Contact value" value={f.contact_value} onChange={(e) => setF({ ...f, contact_value: e.target.value })} />
      <input className="input" required type="url" placeholder="Public page where you found it (https://…)" value={f.source_url} onChange={(e) => setF({ ...f, source_url: e.target.value })} />
      <select className="input" value={f.verification_status} onChange={(e) => setF({ ...f, verification_status: e.target.value })}>
        {["unverified", "verified", "needs_review"].map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
      </select>
      <p className="text-xs text-slate-500">Business channels only — never personal phone numbers or private emails.</p>
      <div className="flex gap-2"><button className="btn">Save</button><button type="button" className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button></div>
    </form>
  );
}
