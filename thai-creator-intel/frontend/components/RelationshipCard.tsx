"use client";
import Link from "next/link";
import { useState } from "react";
import { api, type Relationship } from "@/lib/api";
import { DataLabel, REL_META, Status, fmtDate, humanize } from "./ui";

/** One relationship with its evidence. Shows the source for every claim. */
export default function RelationshipCard({ r, show = "brand", onChange }: { r: Relationship; show?: "brand" | "creator" | "both"; onChange?: (r: Relationship) => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const meta = REL_META[r.relationship_type];

  async function verify(status: string, confidence?: number) {
    setBusy(true); setErr("");
    try {
      const updated = await api<Relationship>(`/api/relationships/${r.id}/verify`, {
        method: "POST", body: JSON.stringify({ verification_status: status, ...(confidence ? { confidence } : {}) }),
      });
      onChange?.(updated);
    } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`h-2 w-2 rounded-full ${meta.color}`} />
        {(show === "brand" || show === "both") && <Link href={`/brands/${r.brand_id}`} className="font-medium hover:text-indigo-700">{r.brand_name}</Link>}
        {show === "both" && <span className="text-slate-400">↔</span>}
        {(show === "creator" || show === "both") && <Link href={`/creators/${r.creator_id}`} className="font-medium hover:text-indigo-700">{r.creator_name}</Link>}
        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">{humanize(r.relationship_type)}</span>
        {r.collaboration_kind && <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-xs font-medium text-indigo-700">{humanize(r.collaboration_kind)}</span>}
        <Status status={r.verification_status} />
        <span className="text-xs text-slate-500">confidence {Math.round(r.confidence * 100)}%</span>
        <DataLabel label={r.evidence.data_label} />
      </div>
      <blockquote className="mt-2 border-l-2 border-slate-200 pl-3 text-sm text-slate-700">{r.evidence.evidence_excerpt}</blockquote>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        <a href={r.evidence.source_url} target="_blank" rel="noopener noreferrer nofollow" className="text-indigo-600 hover:underline">Source ↗</a>
        <span>Evidence: {humanize(r.evidence.evidence_type)}</span>
        <span>Platform: {r.evidence.source_platform}</span>
        <span>Permission: {humanize(r.permission_status)}</span>
        <span>Via: {r.provider_source}</span>
        <span>Found {fmtDate(r.discovered_at)}</span>
        <span>Verified {fmtDate(r.last_verified_at)}</span>
      </div>
      {r.notes && <div className="mt-1 text-xs italic text-slate-500">Note: {r.notes}</div>}
      {onChange && ["needs_review", "unverified"].includes(r.verification_status) && (
        <div className="mt-2 flex flex-wrap gap-2 border-t border-slate-100 pt-2">
          <span className="self-center text-xs text-slate-500">Human review:</span>
          <button className="btn-ghost px-2 py-1 text-xs" disabled={busy} onClick={() => verify("confirmed", Math.max(r.confidence, 0.8))}>✓ Confirm</button>
          <button className="btn-ghost px-2 py-1 text-xs" disabled={busy} onClick={() => verify("high_confidence")}>High confidence</button>
          <button className="btn-ghost px-2 py-1 text-xs text-rose-700" disabled={busy} onClick={() => verify("rejected")}>✕ Reject</button>
        </div>
      )}
      {err && <div className="mt-1 text-xs text-rose-700">{err}</div>}
    </div>
  );
}
