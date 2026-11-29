"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { api, download, qs, type Category, type CreatorSummary, type Page, type Province, type Tier } from "@/lib/api";
import { Avatar, DataLabel, SocialLinks, EmptyState, ErrorBox, Loading, PageHeader, Pagination, TierBadge, fmt, fmtDate, platformName } from "@/components/ui";
import CreatorForm from "./CreatorForm";

const FILTER_KEYS = ["q", "platform", "tier", "region", "province", "category_id", "language", "min_followers",
  "max_followers", "min_engagement", "has_business_contact", "brand_id", "relationship_type", "sort", "foreign_only", "nationality"] as const;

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
  const [showFilters, setShowFilters] = useState(false);
  const [q, setQ] = useState(params.get("q") || "");
  const [busy, setBusy] = useState(false);
  const reqId = useRef(0);

  const filters: Record<string, string> = {};
  FILTER_KEYS.forEach((k) => { const v = params.get(k); if (v) filters[k] = v; });
  const page = Number(params.get("page") || 1);
  const query = qs({ ...filters, sort: filters.sort || "-followers" });
  const activeCount = Object.keys(filters).filter((k) => !["q", "sort"].includes(k)).length;

  useEffect(() => {
    api<Category[]>("/api/categories?kind=creator").then(setCats).catch(() => {});
    api<{ tiers: Tier[] }>("/api/settings/tiers").then((d) => setTiers(d.tiers)).catch(() => {});
    api<{ regions: string[]; provinces: Province[] }>("/api/reference/provinces").then((d) => { setProvinces(d.provinces); setRegions(d.regions); }).catch(() => {});
  }, []);

  // Live search: results update 250 ms after you stop typing.
  useEffect(() => {
    if (q === (params.get("q") || "")) return;
    const t = setTimeout(() => set("q", q), 250);
    return () => clearTimeout(t);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const id = ++reqId.current;
    setBusy(true); setErr(null);
    api<Page<CreatorSummary>>(`/api/creators${query}${query ? "&" : "?"}page=${page}&page_size=25`)
      .then((d) => { if (id === reqId.current) setData(d); })
      .catch((e) => { if (id === reqId.current) setErr(e); })
      .finally(() => { if (id === reqId.current) setBusy(false); });
  }, [query, page]);

  function set(k: string, v: string) {
    const next = new URLSearchParams(params.toString());
    if (v) next.set(k, v); else next.delete(k);
    next.delete("page");
    router.replace(`/creators?${next.toString()}`, { scroll: false });
  }
  const goPage = (p: number) => { const next = new URLSearchParams(params.toString()); next.set("page", String(p)); router.replace(`/creators?${next}`); };
  const shownProvinces = filters.region ? provinces.filter((p) => p.region === filters.region) : provinces;

  return (
    <div>
      <PageHeader title="Creators" subtitle="Foreign (farang) creators living in Thailand — tap a platform to open their profile"
        actions={<>
          <button className="btn-ghost" onClick={() => download(`/api/creators/export.csv${query}`).catch(setErr)}>⬇ CSV</button>
          <button className="btn" onClick={() => setShowForm(!showForm)} aria-expanded={showForm}>{showForm ? "Close" : "+ Add creator"}</button>
        </>} />

      {showForm && <CreatorForm categories={cats} provinces={provinces} onSaved={(id) => router.push(`/creators/${id}`)} />}

      <div className="sticky top-[calc(3rem+env(safe-area-inset-top))] z-10 -mx-4 mb-3 bg-slate-50/95 px-4 py-2 backdrop-blur lg:static lg:mx-0 lg:bg-transparent lg:p-0">
        <label htmlFor="creator-search" className="sr-only">Search creators</label>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <input id="creator-search" type="search" className="input pr-9" value={q} onChange={(e) => setQ(e.target.value)}
              placeholder="Search name, @username, bio — Thai or English" autoComplete="off" enterKeyHint="search" />
            {busy && <span aria-hidden="true" className="absolute right-3 top-1/2 size-3 -translate-y-1/2 rounded-full border-2 border-indigo-300 border-t-indigo-600 motion-safe:animate-spin" />}
          </div>
          <button className="btn-ghost lg:hidden" aria-expanded={showFilters} aria-controls="creator-filters" onClick={() => setShowFilters(!showFilters)}>
            Filters{activeCount ? ` (${activeCount})` : ""}
          </button>
        </div>
        <div className="mt-2 flex gap-1 overflow-x-auto pb-1" role="group" aria-label="Quick filters">
          <button onClick={() => set("foreign_only", filters.foreign_only ? "" : "true")} aria-pressed={!!filters.foreign_only}
            className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${filters.foreign_only ? "bg-indigo-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>Foreigners only</button>
          {[["", "All"], ["th", "Speaks Thai"], ["en", "Speaks English"]].map(([v, l]) => (
            <button key={l} onClick={() => set("language", v)} aria-pressed={(filters.language || "") === v}
              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${(filters.language || "") === v ? "bg-indigo-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>{l}</button>
          ))}
          {tiers.map((t) => (
            <button key={t.tier} onClick={() => set("tier", filters.tier === t.tier ? "" : t.tier)} aria-pressed={filters.tier === t.tier}
              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${filters.tier === t.tier ? "bg-indigo-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>{t.label}</button>
          ))}
        </div>
      </div>

      <div id="creator-filters" className={`card mb-4 grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6 ${showFilters ? "grid" : "hidden lg:grid"}`}>
        <Sel label="Platform" value={filters.platform} onChange={(v) => set("platform", v)}
          options={["instagram", "tiktok", "youtube", "facebook", "x"].map((p) => [p, platformName(p)])} />
        <Sel label="Category" value={filters.category_id} onChange={(v) => set("category_id", v)} options={cats.map((c) => [String(c.id), c.name])} />
        <Sel label="Region" value={filters.region} onChange={(v) => set("region", v)} options={regions.map((r) => [r, r])} />
        <Sel label="Province" value={filters.province} onChange={(v) => set("province", v)} options={shownProvinces.map((p) => [p.en, `${p.en} · ${p.th}`])} />
        <Num label="Min followers" value={filters.min_followers} onChange={(v) => set("min_followers", v)} />
        <Num label="Max followers" value={filters.max_followers} onChange={(v) => set("max_followers", v)} />
        <Num label="Min engagement %" value={filters.min_engagement} onChange={(v) => set("min_engagement", v)} />
        <Sel label="Business contact" value={filters.has_business_contact} onChange={(v) => set("has_business_contact", v)} options={[["true", "Has public contact"], ["false", "No contact yet"]]} />
        <Sel label="Brand relationship" value={filters.relationship_type} onChange={(v) => set("relationship_type", v)}
          options={[["collaborated", "Has collaborations"], ["mentioned", "Mentions brands"], ["wishlist", "Has a brand wishlist"], ["follows", "Verified follows"]]} />
        <Sel label="Sort by" value={filters.sort} onChange={(v) => set("sort", v)} placeholder="Most followers"
          options={[["followers", "Fewest followers"], ["-engagement", "Highest engagement"], ["name", "Name A–Z"], ["-updated", "Recently updated"]]} />
        {Object.keys(filters).length > 0 && <button className="btn-ghost self-end" onClick={() => { setQ(""); router.replace("/creators"); }}>Clear all</button>}
      </div>

      <ErrorBox error={err} />
      {!data && !err && <Loading />}
      {data && data.total === 0 && !Object.keys(filters).length && (
        <EmptyState title="No creators yet" text="Add a creator, look one up through a data provider, or share your public sign-up form with creators."
          href="/discovery" action="Discover creators" />
      )}
      {data && (data.total > 0 || Object.keys(filters).length > 0) && (
        <div className={`card overflow-hidden p-0 transition-opacity ${busy ? "opacity-60" : ""}`} aria-busy={busy}>
          {/* Phones: cards */}
          <ul className="divide-y divide-slate-100 md:hidden">
            {data.items.length === 0 && <li className="p-8 text-center text-sm text-slate-400">No creators match.</li>}
            {data.items.map((c) => (
              <li key={c.id} className="p-3">
                <Link href={`/creators/${c.id}`} className="flex items-center gap-3 active:bg-slate-50">
                  <Avatar name={c.name} url={c.profile_picture_url} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5"><span className="truncate font-medium">{c.display_name || c.name}</span><DataLabel label={c.data_label} /></div>
                    <div className="truncate text-xs text-slate-500">{c.nationality ? `${c.nationality} · ` : ""}{c.category || "—"} · {c.province || "—"}</div>
                    {c.relationship_counts.total ? <div className="mt-0.5 text-xs text-slate-500">{c.relationship_counts.total} brand links</div> : null}
                  </div>
                  <div className="text-right">
                    <div className="font-semibold tabular-nums">{fmt(c.followers)}</div>
                    <TierBadge tier={c.tier} />
                  </div>
                </Link>
                <div className="mt-2 pl-12"><SocialLinks socials={c.socials} name={c.display_name || c.name} /></div>
              </li>
            ))}
          </ul>
          {/* Tablets & computers: table */}
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50">
                <tr><th>Creator</th><th>Social media</th><th>Category</th><th>Location</th><th className="text-right">Followers</th><th className="text-right">Eng.</th><th>Tier</th><th className="text-center">Brands</th><th>Contact</th><th>Verified</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.length === 0 && <tr><td colSpan={10} className="py-10 text-center text-slate-400">No creators match these filters.</td></tr>}
                {data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td><Link href={`/creators/${c.id}`} className="flex items-center gap-2.5">
                      <Avatar name={c.name} url={c.profile_picture_url} />
                      <div className="min-w-0"><div className="flex items-center gap-1.5 font-medium hover:text-indigo-700">{c.display_name || c.name} <DataLabel label={c.data_label} /></div>
                        <div className="text-xs text-slate-500">{c.nationality || `@${c.username}`}</div></div></Link></td>
                    <td><SocialLinks socials={c.socials} name={c.display_name || c.name} /></td>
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

function Sel({ label, value, onChange, options, placeholder = "Any" }: { label: string; value?: string; onChange: (v: string) => void; options: string[][]; placeholder?: string }) {
  const id = `f-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return (
    <div><label htmlFor={id} className="label">{label}</label>
      <select id={id} className="input" value={value || ""} onChange={(e) => onChange(e.target.value)}>
        <option value="">{placeholder}</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select></div>
  );
}

function Num({ label, value, onChange }: { label: string; value?: string; onChange: (v: string) => void }) {
  const id = `f-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return (
    <div><label htmlFor={id} className="label">{label}</label>
      <input id={id} className="input" type="number" inputMode="numeric" min={0} defaultValue={value || ""} key={value || "empty"}
        onKeyDown={(e) => e.key === "Enter" && onChange((e.target as HTMLInputElement).value)}
        onBlur={(e) => e.target.value !== (value || "") && onChange(e.target.value)} /></div>
  );
}

export default function CreatorsPage() {
  return <Suspense fallback={<Loading />}><CreatorsInner /></Suspense>;
}
