"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { api, download, qs, type Category, type CreatorSummary, type Page, type Province, type Tier } from "@/lib/api";
import { Avatar, DataLabel, ErrorBox, Loading, PageHeader, Pagination, TierBadge, fmt, fmtDate, platformName } from "@/components/ui";
import CreatorForm from "./CreatorForm";

const FILTER_KEYS = ["q", "platform", "tier", "region", "province", "category_id", "language", "min_followers",
  "max_followers", "min_engagement", "has_business_contact", "sort"] as const;

function CreatorsInner() {
  const router = useRouter();
  const params = useSearchParams();
  const [data, setData] = useState<Page<CreatorSummary> | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [cats, setCats] = useState<Category[]>([]);
  const [tiers, setTiers] = useState<Tier[]>([]);
  const [provinces, setProvinces] = useState<Province[]>([]);
  const [regions, setRegions] = useState<string[]>([]);
  const [showForm, setShowForm] = useState(false);

  const filters: Record<string, string> = {};
  FILTER_KEYS.forEach((k) => { const v = params.get(k); if (v) filters[k] = v; });
  const page = Number(params.get("page") || 1);
  const query = qs({ ...filters, sort: filters.sort || "-followers" });

  useEffect(() => {
    api<Category[]>("/api/categories?kind=creator").then(setCats).catch(() => {});
    api<{ tiers: Tier[] }>("/api/settings/tiers").then((d) => setTiers(d.tiers)).catch(() => {});
    api<{ regions: string[]; provinces: Province[] }>("/api/reference/provinces").then((d) => { setProvinces(d.provinces); setRegions(d.regions); }).catch(() => {});
  }, []);

  const load = () => {
    setErr(null);
    api<Page<CreatorSummary>>(`/api/creators${query}${query ? "&" : "?"}page=${page}&page_size=25`).then(setData).catch(setErr);
  };
  useEffect(load, [query, page]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params.toString());
    if (v) next.set(k, v); else next.delete(k);
    next.delete("page");
    router.replace(`/creators?${next.toString()}`);
  };
  const goPage = (p: number) => { const next = new URLSearchParams(params.toString()); next.set("page", String(p)); router.replace(`/creators?${next}`); };

  const shownProvinces = filters.region ? provinces.filter((p) => p.region === filters.region) : provinces;

  return (
    <div>
      <PageHeader title="Creator Database" subtitle="Search Thai creators by niche, location, platform, size and brand relationships"
        actions={<>
          <button className="btn-ghost" onClick={() => download(`/api/creators/export.csv${query}`).catch(setErr)}>⬇ Export CSV</button>
          <button className="btn" onClick={() => setShowForm(!showForm)}>{showForm ? "Close" : "+ Add creator"}</button>
        </>} />

      {showForm && <CreatorForm categories={cats} provinces={provinces} onSaved={(id) => router.push(`/creators/${id}`)} />}

      <div className="card mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
        <div className="col-span-2">
          <label className="label">Search (name, @username, bio — Thai or English)</label>
          <input className="input" defaultValue={filters.q || ""} placeholder="e.g. cafe, @mock_ploy_eats, อาหาร"
            onKeyDown={(e) => e.key === "Enter" && set("q", (e.target as HTMLInputElement).value)}
            onBlur={(e) => e.target.value !== (filters.q || "") && set("q", e.target.value)} />
        </div>
        <Sel label="Platform" value={filters.platform} onChange={(v) => set("platform", v)}
          options={["instagram", "tiktok", "youtube", "facebook", "x"].map((p) => [p, platformName(p)])} />
        <Sel label="Tier" value={filters.tier} onChange={(v) => set("tier", v)}
          options={tiers.map((t) => [t.tier, `${t.label} (${fmt(t.min)}–${t.max ? fmt(t.max) : "∞"})`])} />
        <Sel label="Category" value={filters.category_id} onChange={(v) => set("category_id", v)} options={cats.map((c) => [String(c.id), c.name])} />
        <Sel label="Region" value={filters.region} onChange={(v) => { set("region", v); }} options={regions.map((r) => [r, r])} />
        <Sel label="Province" value={filters.province} onChange={(v) => set("province", v)} options={shownProvinces.map((p) => [p.en, `${p.en} · ${p.th}`])} />
        <Sel label="Language" value={filters.language} onChange={(v) => set("language", v)} options={[["th", "Thai"], ["en", "English"]]} />
        <Num label="Min followers" value={filters.min_followers} onChange={(v) => set("min_followers", v)} />
        <Num label="Max followers" value={filters.max_followers} onChange={(v) => set("max_followers", v)} />
        <Num label="Min engagement %" value={filters.min_engagement} onChange={(v) => set("min_engagement", v)} />
        <Sel label="Business contact" value={filters.has_business_contact} onChange={(v) => set("has_business_contact", v)} options={[["true", "Has public contact"], ["false", "No contact yet"]]} />
        <Sel label="Sort by" value={filters.sort} onChange={(v) => set("sort", v)} placeholder="Most followers"
          options={[["followers", "Fewest followers"], ["-engagement", "Highest engagement"], ["name", "Name A–Z"], ["-updated", "Recently updated"]]} />
        {Object.keys(filters).length > 0 && <button className="btn-ghost self-end" onClick={() => router.replace("/creators")}>Clear filters</button>}
      </div>

      <ErrorBox error={err} />
      {!data && !err && <Loading />}
      {data && (
        <div className="card overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50">
                <tr><th>Creator</th><th>Platforms</th><th>Category</th><th>Location</th><th className="text-right">Followers</th><th className="text-right">Eng.</th><th>Tier</th><th className="text-center">Brands</th><th>Contact</th><th>Last verified</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.length === 0 && <tr><td colSpan={10} className="py-10 text-center text-slate-400">No creators match these filters.</td></tr>}
                {data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td>
                      <Link href={`/creators/${c.id}`} className="flex items-center gap-2.5">
                        <Avatar name={c.name} url={c.profile_picture_url} />
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 font-medium text-slate-900 hover:text-indigo-700">{c.display_name || c.name} <DataLabel label={c.data_label} /></div>
                          <div className="text-xs text-slate-500">@{c.username}</div>
                        </div>
                      </Link>
                    </td>
                    <td className="text-xs text-slate-600">{c.platforms.map(platformName).join(", ")}</td>
                    <td className="text-slate-600">{c.category || "—"}</td>
                    <td className="text-slate-600"><div>{c.province || "—"}</div><div className="text-xs text-slate-400">{c.region}</div></td>
                    <td className="text-right font-medium tabular-nums">{fmt(c.followers)}</td>
                    <td className="text-right tabular-nums text-slate-600">{c.engagement_rate != null ? `${c.engagement_rate}%` : "—"}</td>
                    <td><TierBadge tier={c.tier} /></td>
                    <td className="text-center tabular-nums">{c.relationship_counts.total || "—"}</td>
                    <td>{c.has_business_contact ? <span className="text-xs text-emerald-700">✓ Public</span> : <span className="text-xs text-slate-400">None</span>}</td>
                    <td className="whitespace-nowrap text-xs text-slate-500">{fmtDate(c.last_verified_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={goPage} />
        </div>
      )}
    </div>
  );
}

function Sel({ label, value, onChange, options, placeholder = "Any" }: { label: string; value?: string; onChange: (v: string) => void; options: (string[])[]; placeholder?: string }) {
  return (
    <div>
      <label className="label">{label}</label>
      <select className="input" value={value || ""} onChange={(e) => onChange(e.target.value)}>
        <option value="">{placeholder}</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </div>
  );
}

function Num({ label, value, onChange }: { label: string; value?: string; onChange: (v: string) => void }) {
  return (
    <div>
      <label className="label">{label}</label>
      <input className="input" type="number" min={0} defaultValue={value || ""} key={value || "empty"}
        onKeyDown={(e) => e.key === "Enter" && onChange((e.target as HTMLInputElement).value)}
        onBlur={(e) => e.target.value !== (value || "") && onChange(e.target.value)} />
    </div>
  );
}

export default function CreatorsPage() {
  return <Suspense fallback={<Loading />}><CreatorsInner /></Suspense>;
}
