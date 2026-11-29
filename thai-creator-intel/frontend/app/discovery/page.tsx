"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, qs } from "@/lib/api";
import { DataLabel, ErrorBox, PageHeader, fmt, platformName } from "@/components/ui";

interface ProviderInfo { name: string; display_name: string; enabled: boolean; disabled_reason: string | null }
interface Result { platform: string; username: string; display_name: string | null; follower_count: number | null; engagement_rate: number | null; location: string | null; category: string | null; data_label: string }

export default function DiscoveryPage() {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [provider, setProvider] = useState("mock");
  const [f, setF] = useState({ keyword: "", platform: "instagram", location: "", min_followers: "", max_followers: "" });
  const [results, setResults] = useState<Result[] | null>(null);
  const [imported, setImported] = useState<Record<string, number>>({});
  const [err, setErr] = useState<unknown>(null);

  useEffect(() => { api<ProviderInfo[]>("/api/providers").then(setProviders).catch(setErr); }, []);

  async function search(e?: React.FormEvent) {
    e?.preventDefault(); setErr(null); setResults(null);
    try { setResults((await api<{ items: Result[] }>(`/api/providers/${provider}/search${qs(f)}`)).items); } catch (x) { setErr(x); }
  }
  async function importOne(r: Result) {
    setErr(null);
    try {
      const out = await api<{ creator_id: number }>(`/api/providers/${provider}/import${qs({ platform: r.platform, username: r.username })}`, { method: "POST" });
      setImported({ ...imported, [r.username]: out.creator_id });
    } catch (x) { setErr(x); }
  }

  return (
    <div>
      <PageHeader title="Creator Discovery" subtitle="Find new creators through approved data providers, then add them to the database" />
      <div className="mb-4 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
        Providers work only after their keys are set <b>and</b> you approve them in <Link href="/providers" className="underline">Data Providers</Link>.
        YouTube supports keyword search; Instagram&apos;s official API only looks up an <b>exact username</b> of a professional account (no keyword search, no following lists).
        For nano and local creators, share the public <a href="/submit" target="_blank" className="underline">creator submission form</a>.
      </div>
      <form onSubmit={search} className="card mb-4 grid grid-cols-2 gap-3 md:grid-cols-6">
        <div><label className="label">Provider</label>
          <select className="input" value={provider} onChange={(e) => setProvider(e.target.value)}>
            {providers.map((p) => <option key={p.name} value={p.name} disabled={!p.enabled}>{p.display_name}{p.enabled ? "" : " (disabled)"}</option>)}
          </select>{providers.find((p) => p.name === provider)?.disabled_reason && <p className="mt-1 text-[11px] text-amber-700">{providers.find((p) => p.name === provider)?.disabled_reason}</p>}</div>
        <div><label className="label">Keyword</label><input className="input" value={f.keyword} onChange={(e) => setF({ ...f, keyword: e.target.value })} /></div>
        <div><label className="label">Platform</label><select className="input" value={f.platform} onChange={(e) => setF({ ...f, platform: e.target.value })}>{["instagram", "tiktok", "youtube", "facebook", "x"].map((p) => <option key={p} value={p}>{platformName(p)}</option>)}</select></div>
        <div><label className="label">Location</label><input className="input" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} placeholder="e.g. Phuket" /></div>
        <div><label className="label">Min followers</label><input className="input" type="number" min={0} value={f.min_followers} onChange={(e) => setF({ ...f, min_followers: e.target.value })} /></div>
        <div className="flex items-end"><button className="btn w-full">Search</button></div>
      </form>
      <ErrorBox error={err} />
      {results && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-slate-100 bg-slate-50"><tr><th>Account</th><th>Platform</th><th>Category</th><th>Location</th><th className="text-right">Followers</th><th className="text-right">Eng.</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {results.length === 0 && <tr><td colSpan={7} className="py-8 text-center text-slate-400">No results from this provider.</td></tr>}
              {results.map((r) => (
                <tr key={r.platform + r.username}>
                  <td><div className="flex items-center gap-1.5 font-medium">{r.display_name} <DataLabel label={r.data_label} /></div><div className="text-xs text-slate-500">@{r.username}</div></td>
                  <td>{platformName(r.platform)}</td><td>{r.category || "—"}</td><td>{r.location || "—"}</td>
                  <td className="text-right tabular-nums">{fmt(r.follower_count)}</td><td className="text-right">{r.engagement_rate ?? "—"}%</td>
                  <td className="text-right">{imported[r.username]
                    ? <Link className="text-sm text-emerald-700" href={`/creators/${imported[r.username]}`}>✓ Added — view</Link>
                    : <button className="btn-ghost px-2 py-1 text-xs" onClick={() => importOne(r)}>+ Add to database</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
