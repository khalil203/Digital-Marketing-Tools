"use client";
import Link from "next/link";
import type { ReactNode } from "react";

export const fmt = (n: number | null | undefined) =>
  n === null || n === undefined ? "—" : n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)}M` : n >= 10_000 ? `${Math.round(n / 1000)}K` : n.toLocaleString();

export const fmtDate = (s: string | null | undefined) =>
  s ? new Date(s).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "—";

export const PLATFORM_LABEL: Record<string, string> = { instagram: "Instagram", tiktok: "TikTok", youtube: "YouTube", facebook: "Facebook", x: "X", other: "Other" };
export const platformName = (p: string) => PLATFORM_LABEL[p] || p;

export const humanize = (s: string | null | undefined) => (s ? s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()) : "—");

const LABEL_STYLES: Record<string, string> = {
  mock: "bg-amber-100 text-amber-800 ring-amber-300",
  verified: "bg-emerald-100 text-emerald-800 ring-emerald-300",
  unverified: "bg-slate-100 text-slate-700 ring-slate-300",
  estimated: "bg-sky-100 text-sky-800 ring-sky-300",
};

/** Rule 11: every record shows whether it is mock, verified, unverified or estimated. */
export function DataLabel({ label }: { label: string }) {
  return (
    <span className={`inline-flex rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ring-1 ${LABEL_STYLES[label] || LABEL_STYLES.unverified}`}>
      {label}
    </span>
  );
}

const STATUS_STYLES: Record<string, string> = {
  confirmed: "bg-emerald-600 text-white",
  high_confidence: "bg-emerald-100 text-emerald-800",
  needs_review: "bg-amber-100 text-amber-800",
  unverified: "bg-slate-200 text-slate-700",
  rejected: "bg-rose-100 text-rose-700 line-through",
  expired: "bg-slate-100 text-slate-500",
  verified: "bg-emerald-100 text-emerald-800",
  invalid: "bg-rose-100 text-rose-700",
};

export function Status({ status }: { status: string }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[status] || STATUS_STYLES.unverified}`}>{humanize(status)}</span>;
}

const TIER_STYLES: Record<string, string> = {
  nano: "bg-teal-50 text-teal-700", micro: "bg-sky-50 text-sky-700", mid: "bg-indigo-50 text-indigo-700",
  macro: "bg-violet-50 text-violet-700", mega: "bg-fuchsia-50 text-fuchsia-700",
};
export function TierBadge({ tier }: { tier: string | null }) {
  if (!tier) return <span className="text-slate-400">—</span>;
  return <span className={`rounded-full px-2 py-0.5 text-xs font-semibold capitalize ${TIER_STYLES[tier] || "bg-slate-100 text-slate-700"}`}>{tier}</span>;
}

export const REL_META: Record<string, { label: string; color: string; help: string }> = {
  collaborated: { label: "Collaborations", color: "bg-indigo-600", help: "Public evidence of a brand collaboration. The kind (paid, gifted, affiliate, event…) is always shown." },
  follows: { label: "Following", color: "bg-emerald-600", help: "Only shown when consented or licensed data explicitly confirms the follow. A following count is not a following list." },
  wishlist: { label: "Wishlist", color: "bg-amber-500", help: "The creator explicitly said they want to work with this brand." },
  mentioned: { label: "Mentions", color: "bg-slate-500", help: "The creator mentioned or tagged the brand. A mention is not proof of a collaboration." },
};

export function Avatar({ name, url }: { name: string; url?: string | null }) {
  const initials = name.replace(/\[MOCK\]/, "").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
  // eslint-disable-next-line @next/next/no-img-element
  if (url) return <img src={url} alt="" loading="lazy" className="size-9 shrink-0 rounded-full object-cover" />;
  return <div aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">{initials}</div>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-balance text-2xl font-bold">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  const msg = error instanceof Error ? error.message : String(error);
  const offline = msg.includes("fetch") || msg.includes("NetworkError");
  return (
    <div role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
      {offline ? "Cannot reach the API. Is the backend running? (see README → Step 4)" : msg}
    </div>
  );
}

export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3 py-2 motion-safe:animate-pulse">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4">
          <div className="size-9 rounded-full bg-slate-200" />
          <div className="flex-1 space-y-2"><div className="h-3 w-1/3 rounded bg-slate-200" /><div className="h-3 w-1/2 rounded bg-slate-100" /></div>
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ title, text, href, action }: { title: string; text: string; href: string; action: string }) {
  return (
    <div className="card py-10 text-center">
      <h2 className="text-balance font-semibold">{title}</h2>
      <p className="mx-auto mt-1 max-w-md text-pretty text-sm text-slate-500">{text}</p>
      <Link href={href} className="btn mt-4">{action}</Link>
    </div>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex items-center justify-between gap-2 border-t border-slate-100 px-3 py-2 text-sm text-slate-500">
      <span>{total.toLocaleString()} result{total === 1 ? "" : "s"}</span>
      <div className="flex items-center gap-2">
        <button className="btn-ghost px-2 py-1" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}>‹ Prev</button>
        <span className="tabular-nums">Page {page} / {pages}</span>
        <button className="btn-ghost px-2 py-1" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next ›</button>
      </div>
    </div>
  );
}

export function ComingSoon({ title, phase, items }: { title: string; phase: string; items: string[] }) {
  return (
    <div>
      <PageHeader title={title} subtitle={`Planned for ${phase}`} />
      <div className="card max-w-2xl">
        <p className="text-sm text-slate-600">This section is part of the roadmap and is not built yet. The database tables it needs already exist.</p>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">{items.map((i) => <li key={i}>{i}</li>)}</ul>
        <Link href="/" className="btn-ghost mt-4">← Back to dashboard</Link>
      </div>
    </div>
  );
}

const SOCIAL_STYLE: Record<string, string> = {
  instagram: "bg-pink-50 text-pink-700 ring-pink-200", tiktok: "bg-slate-900 text-white ring-slate-900",
  youtube: "bg-red-50 text-red-700 ring-red-200", facebook: "bg-blue-50 text-blue-700 ring-blue-200",
};

/** One-tap buttons that open each social profile in its app or a new tab. */
export function SocialLinks({ socials, name, big = false }: { socials: { platform: string; username: string; url: string | null; followers?: number | null }[]; name: string; big?: boolean }) {
  const list = socials.filter((s) => s.url);
  if (!list.length) {
    const q = encodeURIComponent(`${name} instagram tiktok youtube`);
    return (
      <a href={`https://www.google.com/search?q=${q}`} target="_blank" rel="noopener noreferrer nofollow"
        aria-label={`Search the web for ${name}'s social media`}
        className={`inline-flex items-center gap-1 rounded-full bg-white font-medium text-slate-600 ring-1 ring-dashed ring-slate-300 ${big ? "min-h-11 px-4 text-sm" : "min-h-8 px-2.5 text-xs"}`}>
        Find online <span aria-hidden="true">↗</span>
      </a>
    );
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {list.map((s) => (
        <a key={`${s.platform}-${s.username}`} href={s.url!} target="_blank" rel="noopener noreferrer nofollow"
          aria-label={`Open ${name} on ${platformName(s.platform)} (@${s.username})`}
          className={`inline-flex items-center gap-1 rounded-full font-medium ring-1 ${big ? "min-h-11 px-4 text-sm" : "min-h-8 px-2.5 text-xs"} ${SOCIAL_STYLE[s.platform] || "bg-white text-slate-700 ring-slate-200"}`}>
          {platformName(s.platform)}{s.followers ? <span className="tabular-nums opacity-75">{fmt(s.followers)}</span> : null}
          <span aria-hidden="true">↗</span>
        </a>
      ))}
    </div>
  );
}
