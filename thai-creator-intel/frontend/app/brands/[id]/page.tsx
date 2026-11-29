"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, type BrandDetail, type RelType, type Relationship } from "@/lib/api";
import RelationshipCard from "@/components/RelationshipCard";
import { DataLabel, ErrorBox, Loading, REL_META, Status, humanize, platformName } from "@/components/ui";

const ORDER: RelType[] = ["follows", "collaborated", "mentioned", "wishlist"];

export default function BrandPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [b, setB] = useState<BrandDetail | null>(null);
  const [groups, setGroups] = useState<Record<RelType, Relationship[]> | null>(null);
  const [err, setErr] = useState<unknown>(null);

  useEffect(() => {
    api<BrandDetail>(`/api/brands/${id}`).then(setB).catch(setErr);
    api<{ observed: Record<RelType, Relationship[]> }>(`/api/brands/${id}/creators`).then((d) => setGroups(d.observed)).catch(setErr);
  }, [id]);

  if (err) return <ErrorBox error={err} />;
  if (!b || !groups) return <Loading />;
  const update = (t: RelType) => (u: Relationship) => setGroups({ ...groups, [t]: groups[t].map((x) => (x.id === u.id ? u : x)) });

  return (
    <div className="space-y-4">
      <Link href="/brands" className="text-sm text-indigo-600 hover:underline">← Brand Database</Link>
      <div className="card">
        <div className="flex flex-wrap items-center gap-2"><h1 className="text-xl font-bold">{b.brand_name}</h1><DataLabel label={b.data_label} /></div>
        <div className="text-sm text-slate-500">{[b.category, b.industry, b.country].filter(Boolean).join(" · ")}</div>
        {b.description && <p className="mt-2 text-sm text-slate-700">{b.description}</p>}
        <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {b.website && <a href={b.website} target="_blank" rel="noopener noreferrer nofollow" className="text-indigo-600 hover:underline">{b.website} ↗</a>}
          {b.social_accounts.map((s) => <span key={s.id} className="text-slate-600">{platformName(s.platform)}: @{s.username}</span>)}
          {b.pr_agency && <span className="text-slate-600">PR agency: {b.pr_agency}</span>}
        </div>
        {b.contacts.length > 0 && (
          <div className="mt-3 border-t border-slate-100 pt-3">
            <div className="label">Public contacts</div>
            {b.contacts.map((c) => <div key={c.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="text-xs text-slate-500">{humanize(c.contact_type)}</span>{c.contact_value}<Status status={c.verification_status} /><a href={c.source_url} target="_blank" rel="noopener noreferrer nofollow" className="text-xs text-indigo-600">source ↗</a></div>)}
          </div>
        )}
      </div>

      <p className="text-sm text-slate-500">Each relationship type is listed separately and never combined. Rejected or expired records are shown struck through.</p>
      <div className="grid gap-4 xl:grid-cols-2">
        {ORDER.map((t) => (
          <section key={t} className="card">
            <h2 className="flex items-center gap-2 font-semibold"><span className={`h-2.5 w-2.5 rounded-full ${REL_META[t].color}`} />Creators — {REL_META[t].label} <span className="text-sm font-normal text-slate-400">({groups[t].length})</span></h2>
            <p className="mb-3 mt-1 text-xs text-slate-500">{REL_META[t].help}</p>
            <div className="space-y-2">
              {groups[t].length === 0 && <p className="py-3 text-center text-sm text-slate-400">None recorded.</p>}
              {groups[t].map((r) => <RelationshipCard key={r.id} r={r} show="creator" onChange={update(t)} />)}
            </div>
          </section>
        ))}
        <Prospects brandId={b.id} />
      </div>
    </div>
  );
}

interface Prospect { creator_id: number; creator_name: string; category: string | null; province: string | null; followers: number; data_label: string;
  score: number; reasons: { points: number; reason: string }[] }

function Prospects({ brandId }: { brandId: number }) {
  const [items, setItems] = useState<Prospect[] | null>(null);
  useEffect(() => { api<{ items: Prospect[] }>(`/api/brands/${brandId}/prospects`).then((d) => setItems(d.items)).catch(() => setItems([])); }, [brandId]);
  return (
    <section className="card border-violet-200 xl:col-span-2">
      <h2 className="font-semibold">Potential future campaign matches <span className="ml-1 rounded bg-violet-100 px-1.5 text-[10px] font-bold uppercase text-violet-700">Prediction</span></h2>
      <p className="mb-3 mt-1 text-xs text-slate-500">Creators with no recorded relationship with this brand, ranked by transparent affinity signals. Not confirmed relationships.</p>
      {!items ? <Loading /> : items.length === 0 ? <p className="text-sm text-slate-400">No prospects with enough signals yet.</p> : (
        <div className="grid gap-2 md:grid-cols-2">{items.map((p) => (
          <div key={p.creator_id} className="rounded-lg border border-slate-200 p-2 text-sm">
            <div className="flex items-center justify-between gap-2"><Link href={`/creators/${p.creator_id}`} className="font-medium hover:text-indigo-700">{p.creator_name}</Link>
              <span className="rounded-full bg-violet-600 px-2 text-xs font-bold text-white">{p.score}</span></div>
            <div className="text-xs text-slate-500">{p.category} · {p.province} · {p.followers.toLocaleString()} followers <DataLabel label={p.data_label} /></div>
            <ul className="mt-1 text-xs text-slate-600">{p.reasons.map((r) => <li key={r.reason}>+{r.points} {r.reason}</li>)}</ul>
          </div>))}</div>
      )}
    </section>
  );
}
