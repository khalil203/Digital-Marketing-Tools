"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { CampaignForm, type Campaign } from "@/components/CampaignForm";
import { ErrorBox, Loading, PageHeader, Status, fmtDate } from "@/components/ui";

export default function CampaignsPage() {
  const router = useRouter();
  const [items, setItems] = useState<Campaign[] | null>(null);
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { api<Campaign[]>("/api/campaigns").then(setItems).catch(setErr); }, []);
  return (
    <div>
      <PageHeader title="Campaign Research" subtitle="Describe a campaign, get transparent creator matches, build a shortlist and a proposal"
        actions={<button className="btn" onClick={() => setOpen(!open)}>{open ? "Close" : "+ New campaign"}</button>} />
      {open && <CampaignForm onSaved={(id) => router.push(`/campaigns/${id}`)} />}
      <ErrorBox error={err} />
      {!items && !err && <Loading />}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {items?.length === 0 && <div className="card text-sm text-slate-400">No campaigns yet — create one to see matching creators.</div>}
        {items?.map((c) => (
          <Link key={c.id} href={`/campaigns/${c.id}`} className="card block hover:border-indigo-300">
            <div className="flex items-center justify-between gap-2"><b>{c.campaign_name}</b><Status status={c.status === "active" ? "confirmed" : c.status === "draft" ? "unverified" : "expired"} /></div>
            <div className="mt-1 text-sm text-slate-500">{c.brand_name || "No brand"} · {c.creator_category || "Any category"} · {c.location || "Nationwide"}</div>
            <div className="mt-2 flex gap-4 text-xs text-slate-500"><span>{c.shortlist_count} shortlisted</span><span>{c.budget != null ? `฿${c.budget.toLocaleString()}` : "No budget"}</span><span>{fmtDate(c.start_date)}</span></div>
          </Link>
        ))}
      </div>
    </div>
  );
}
