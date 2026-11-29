"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Tier } from "@/lib/api";
import { useRouter } from "next/navigation";
import { EmptyState, ErrorBox, Loading, PageHeader } from "@/components/ui";

interface Stats {
  total_creators: number; creators_by_platform: Record<string, number>; creators_by_tier: Record<string, number>;
  tiers: Tier[]; total_brands: number; confirmed_collaborations: number; verified_follows: number;
  wishlist_relationships: number; new_creators_30d: number; pending_verification: number;
  creators_by_region: Record<string, number>; creators_by_category: Record<string, number>;
  creators_by_data_label: Record<string, number>;
}

function Stat({ label, value, href, tone = "text-slate-900" }: { label: string; value: number; href?: string; tone?: string }) {
  const body = (
    <div className="card h-full transition hover:border-indigo-300">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-bold tabular-nums ${tone}`}>{value.toLocaleString()}</div>
    </div>
  );
  return href ? <Link href={href}>{body}</Link> : body;
}

function Bars({ title, data, hrefFor }: { title: string; data: [string, number][]; hrefFor?: (k: string) => string }) {
  const max = Math.max(1, ...data.map(([, v]) => v));
  return (
    <div className="card">
      <h2 className="mb-3 text-sm font-semibold">{title}</h2>
      <div className="space-y-2">
        {data.length === 0 && <div className="text-sm text-slate-400">No data yet</div>}
        {data.map(([k, v]) => {
          const row = (
            <div className="grid grid-cols-[7.5rem_1fr_2.5rem] items-center gap-2 text-sm">
              <span className="truncate text-slate-600">{k}</span>
              <div className="h-2.5 rounded-full bg-slate-100"><div className="h-2.5 rounded-full bg-indigo-500" style={{ width: `${(v / max) * 100}%` }} /></div>
              <span className="text-right tabular-nums text-slate-700">{v}</span>
            </div>
          );
          return hrefFor ? <Link key={k} href={hrefFor(k)} className="block rounded hover:bg-slate-50">{row}</Link> : <div key={k}>{row}</div>;
        })}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [s, setS] = useState<Stats | null>(null);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { api<Stats>("/api/dashboard/stats").then(setS).catch(setErr); }, []);

  const mock = s?.creators_by_data_label?.mock || 0;
  const router = useRouter();
  return (
    <div>
      <PageHeader title="Dashboard" subtitle="Thailand creator and brand intelligence at a glance" />
      <form role="search" className="mb-4" onSubmit={(e) => { e.preventDefault(); const v = new FormData(e.currentTarget).get("q"); router.push(`/creators?q=${encodeURIComponent(String(v || ""))}`); }}>
        <label htmlFor="home-search" className="sr-only">Search creators</label>
        <input id="home-search" name="q" type="search" enterKeyHint="search" className="input py-3 text-base" placeholder="Search creators by name, @username or keyword…" />
      </form>
      {s && s.total_creators === 0 && (
        <div className="mb-4"><EmptyState title="Let's add your first creators"
          text="Look creators up on YouTube or Instagram, add them by hand, or share your public sign-up form (/submit) so creators add themselves."
          href="/discovery" action="Start discovering" /></div>
      )}
      <ErrorBox error={err} />
      {!s && !err && <Loading rows={3} />}
      {s && (
        <>
          {mock > 0 && (
            <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              <b>{mock} of {s.total_creators} creators are MOCK data</b> — fictional records for development. No real creator or brand is represented yet.
            </div>
          )}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
            <Stat label="Total creators" value={s.total_creators} href="/creators" />
            <Stat label="Instagram creators" value={s.creators_by_platform.instagram || 0} href="/creators?platform=instagram" />
            <Stat label="TikTok creators" value={s.creators_by_platform.tiktok || 0} href="/creators?platform=tiktok" />
            <Stat label="YouTube creators" value={s.creators_by_platform.youtube || 0} href="/creators?platform=youtube" />
            <Stat label="Total brands" value={s.total_brands} href="/brands" />
            <Stat label="Nano influencers" value={s.creators_by_tier.nano || 0} href="/creators?tier=nano" />
            <Stat label="Micro influencers" value={s.creators_by_tier.micro || 0} href="/creators?tier=micro" />
            <Stat label="Macro influencers" value={s.creators_by_tier.macro || 0} href="/creators?tier=macro" />
            <Stat label="Confirmed collaborations" value={s.confirmed_collaborations} tone="text-indigo-700" href="/relationships?relationship_type=collaborated&verification_status=confirmed" />
            <Stat label="Verified follows" value={s.verified_follows} tone="text-emerald-700" href="/relationships?relationship_type=follows" />
            <Stat label="Wishlist relationships" value={s.wishlist_relationships} tone="text-amber-600" href="/relationships?relationship_type=wishlist" />
            <Stat label="New creators (30 days)" value={s.new_creators_30d} />
            <Stat label="Pending verification" value={s.pending_verification} tone="text-rose-600" href="/relationships?verification_status=needs_review" />
          </div>
          <div className="mt-5 grid gap-4 lg:grid-cols-3">
            <Bars title="Creators by tier" data={s.tiers.map((t) => [t.label, s.creators_by_tier[t.tier] || 0])}
              hrefFor={(label) => `/creators?tier=${s.tiers.find((t) => t.label === label)?.tier}`} />
            <Bars title="Creators by region" data={Object.entries(s.creators_by_region).sort((a, b) => b[1] - a[1])}
              hrefFor={(r) => `/creators?region=${r}`} />
            <Bars title="Creators by category" data={Object.entries(s.creators_by_category).sort((a, b) => b[1] - a[1]).slice(0, 8)} />
          </div>
        </>
      )}
    </div>
  );
}
