"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { DataLabel, ErrorBox, Loading, PageHeader } from "@/components/ui";

interface Opp { creator_id: number; creator_name: string; brand_id: number; brand_name: string; category: string | null; data_label: string;
  score: number; reasons: { points: number; reason: string; basis: string }[] }

export default function Opportunities() {
  const [min, setMin] = useState(30);
  const [data, setData] = useState<{ items: Opp[]; disclaimer: string } | null>(null);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { setData(null); api<{ items: Opp[]; disclaimer: string }>(`/api/opportunities?min_score=${min}`).then(setData).catch(setErr); }, [min]);
  return (
    <div>
      <PageHeader title="Opportunities" subtitle="Predicted creator ↔ brand matches with no relationship yet — every point is explained" />
      <div className="mb-4 rounded-lg border border-violet-200 bg-violet-50 p-3 text-sm text-violet-900">These are <b>predictions</b>, not relationships. Use them as research leads; confirm interest before any outreach.</div>
      <div className="mb-4 flex items-center gap-3 text-sm"><label>Minimum score</label><input type="range" min={10} max={80} step={5} value={min} onChange={(e) => setMin(Number(e.target.value))} /><b>{min}</b></div>
      <ErrorBox error={err} />
      {!data && !err && <Loading />}
      <div className="grid gap-3 lg:grid-cols-2">
        {data?.items.length === 0 && <div className="card text-sm text-slate-400">No opportunities above this score.</div>}
        {data?.items.map((o) => (
          <div key={`${o.creator_id}-${o.brand_id}`} className="card">
            <div className="flex items-center justify-between gap-2">
              <div className="text-sm"><Link href={`/creators/${o.creator_id}`} className="font-semibold hover:text-indigo-700">{o.creator_name}</Link><span className="mx-1 text-slate-400">→</span>
                <Link href={`/brands/${o.brand_id}`} className="font-semibold hover:text-indigo-700">{o.brand_name}</Link> <DataLabel label={o.data_label} /></div>
              <div className="rounded-full bg-violet-600 px-2.5 py-0.5 text-sm font-bold text-white">{o.score}</div>
            </div>
            <ul className="mt-2 space-y-0.5 text-xs text-slate-600">{o.reasons.map((r) => <li key={r.reason}><b className="tabular-nums">+{r.points}</b> {r.reason} <span className="text-slate-400">({r.basis})</span></li>)}</ul>
          </div>
        ))}
      </div>
    </div>
  );
}
