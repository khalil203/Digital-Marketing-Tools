"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { api, qs, type BrandSummary, type CreatorSummary, type Page, type RelType, type Relationship, type Vocab } from "@/lib/api";
import RelationshipCard from "@/components/RelationshipCard";
import { ErrorBox, Loading, PageHeader, Pagination, REL_META, humanize } from "@/components/ui";

function Inner() {
  const router = useRouter();
  const params = useSearchParams();
  const f = { creator_id: params.get("creator_id") || "", brand_id: params.get("brand_id") || "",
    relationship_type: params.get("relationship_type") || "", verification_status: params.get("verification_status") || "" };
  const page = Number(params.get("page") || 1);
  const [data, setData] = useState<Page<Relationship> | null>(null);
  const [vocab, setVocab] = useState<Vocab | null>(null);
  const [creators, setCreators] = useState<CreatorSummary[]>([]);
  const [brands, setBrands] = useState<BrandSummary[]>([]);
  const [err, setErr] = useState<unknown>(null);
  const key = JSON.stringify(f) + page;

  const load = () => api<Page<Relationship>>(`/api/relationships${qs({ ...f, page, page_size: 25 })}`).then(setData).catch(setErr);
  useEffect(() => {
    api<Vocab>("/api/reference/vocabularies").then(setVocab).catch(setErr);
    api<Page<CreatorSummary>>("/api/creators?page_size=100&sort=name").then((d) => setCreators(d.items)).catch(() => {});
    api<Page<BrandSummary>>("/api/brands?page_size=100").then((d) => setBrands(d.items)).catch(() => {});
  }, []);
  useEffect(() => { load(); }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (k: string, v: string) => { const n = new URLSearchParams(params.toString()); if (v) n.set(k, v); else n.delete(k); n.delete("page"); router.replace(`/relationships?${n}`); };

  return (
    <div>
      <PageHeader title="Brand Relationships" subtitle="Every relationship is backed by a source. Uncertain findings wait for human review." />
      <ErrorBox error={err} />
      <div className="card mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Sel label="Creator" value={f.creator_id} onChange={(v) => set("creator_id", v)} options={creators.map((c) => [String(c.id), c.name])} />
        <Sel label="Brand" value={f.brand_id} onChange={(v) => set("brand_id", v)} options={brands.map((b) => [String(b.id), b.brand_name])} />
        <Sel label="Type" value={f.relationship_type} onChange={(v) => set("relationship_type", v)} options={(vocab?.relationship_types || []).map((t) => [t, REL_META[t].label])} />
        <Sel label="Verification" value={f.verification_status} onChange={(v) => set("verification_status", v)} options={(vocab?.verification_statuses || []).map((s) => [s, humanize(s)])} />
      </div>

      {vocab && <AddRelationship vocab={vocab} creators={creators} brands={brands} defaultCreator={f.creator_id} onSaved={load} />}

      {!data && !err && <Loading />}
      {data && (
        <div className="card p-0">
          <div className="space-y-2 p-3">
            {data.items.length === 0 && <p className="py-6 text-center text-sm text-slate-400">No relationships match.</p>}
            {data.items.map((r) => <RelationshipCard key={r.id} r={r} show="both" onChange={(u) => setData({ ...data, items: data.items.map((x) => (x.id === u.id ? u : x)) })} />)}
          </div>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={(p) => set("page", String(p))} />
        </div>
      )}
    </div>
  );
}

function AddRelationship({ vocab, creators, brands, defaultCreator, onSaved }: { vocab: Vocab; creators: CreatorSummary[]; brands: BrandSummary[]; defaultCreator: string; onSaved: () => void }) {
  const [open, setOpen] = useState(typeof window !== "undefined" && window.location.hash === "#add");
  const blank = { creator_id: defaultCreator, brand_id: "", relationship_type: "mentioned" as RelType, collaboration_kind: "", confidence: "0.6",
    verification_status: "needs_review", source_url: "", source_platform: "instagram", evidence_type: "tag_or_mention", evidence_excerpt: "", permission_status: "public", notes: "" };
  const [f, setF] = useState(blank);
  const [err, setErr] = useState<unknown>(null);
  const allowed = vocab.allowed_evidence_for_relationship[f.relationship_type];

  const setType = (t: RelType) => {
    const ev = vocab.allowed_evidence_for_relationship[t];
    setF({ ...f, relationship_type: t, evidence_type: ev.includes(f.evidence_type) ? f.evidence_type : ev[0],
      collaboration_kind: t === "collaborated" ? f.collaboration_kind || "paid_partnership" : "",
      permission_status: t === "follows" ? "consented" : f.permission_status });
  };

  async function save(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    try {
      await api("/api/relationships", { method: "POST", body: JSON.stringify({
        creator_id: Number(f.creator_id), brand_id: Number(f.brand_id), relationship_type: f.relationship_type,
        collaboration_kind: f.collaboration_kind || null, confidence: Number(f.confidence), verification_status: f.verification_status,
        notes: f.notes || null,
        evidence: { source_url: f.source_url, source_platform: f.source_platform, evidence_type: f.evidence_type,
          evidence_excerpt: f.evidence_excerpt, permission_status: f.permission_status, collection_method: "manual_research" },
      }) });
      setF(blank); setOpen(false); onSaved();
    } catch (x) { setErr(x); }
  }

  if (!open) return <button id="add" className="btn mb-4" onClick={() => setOpen(true)}>+ Record a relationship with evidence</button>;
  return (
    <form id="add" onSubmit={save} className="card mb-4">
      <h2 className="font-semibold">Record a relationship</h2>
      <p className="mb-3 text-xs text-slate-500">{REL_META[f.relationship_type].help} The server rejects evidence that does not support the chosen type.</p>
      <ErrorBox error={err} />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Sel label="Creator *" value={f.creator_id} required onChange={(v) => setF({ ...f, creator_id: v })} options={creators.map((c) => [String(c.id), c.name])} placeholder="Choose…" />
        <Sel label="Brand *" value={f.brand_id} required onChange={(v) => setF({ ...f, brand_id: v })} options={brands.map((b) => [String(b.id), b.brand_name])} placeholder="Choose…" />
        <Sel label="Relationship type *" value={f.relationship_type} onChange={(v) => setType(v as RelType)} options={vocab.relationship_types.map((t) => [t, REL_META[t].label])} placeholder="" />
        {f.relationship_type === "collaborated"
          ? <Sel label="Collaboration kind *" value={f.collaboration_kind} onChange={(v) => setF({ ...f, collaboration_kind: v })} options={vocab.collaboration_kinds.map((k) => [k, humanize(k)])} placeholder="" />
          : <div />}
        <Sel label="Evidence type *" value={f.evidence_type} onChange={(v) => setF({ ...f, evidence_type: v })} options={allowed.map((e) => [e, humanize(e)])} placeholder="" />
        <div className="sm:col-span-2"><label className="label">Source URL *</label><input className="input" type="url" required value={f.source_url} onChange={(e) => setF({ ...f, source_url: e.target.value })} placeholder="https://… (public post, press release, interview)" /></div>
        <div><label className="label">Source platform *</label><input className="input" required value={f.source_platform} onChange={(e) => setF({ ...f, source_platform: e.target.value })} /></div>
        <div className="sm:col-span-2 lg:col-span-4"><label className="label">Evidence excerpt * (quote or describe exactly what the source shows)</label><textarea className="input" rows={2} required minLength={5} value={f.evidence_excerpt} onChange={(e) => setF({ ...f, evidence_excerpt: e.target.value })} /></div>
        <Sel label="Permission" value={f.permission_status} onChange={(v) => setF({ ...f, permission_status: v })} options={vocab.permission_statuses.map((p) => [p, humanize(p)])} placeholder="" />
        <div><label className="label">Confidence (0–1)</label><input className="input" type="number" step="0.05" min={0} max={1} value={f.confidence} onChange={(e) => setF({ ...f, confidence: e.target.value })} /></div>
        <Sel label="Verification" value={f.verification_status} onChange={(v) => setF({ ...f, verification_status: v })} options={vocab.verification_statuses.map((s) => [s, humanize(s)])} placeholder="" />
        <div><label className="label">Notes</label><input className="input" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></div>
      </div>
      <div className="mt-3 flex gap-2"><button className="btn">Save relationship</button><button type="button" className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button></div>
    </form>
  );
}

function Sel({ label, value, onChange, options, placeholder = "Any", required }: { label: string; value: string; onChange: (v: string) => void; options: string[][]; placeholder?: string; required?: boolean }) {
  return (
    <div><label className="label">{label}</label>
      <select className="input" value={value} required={required} onChange={(e) => onChange(e.target.value)}>
        {placeholder !== "" && <option value="">{placeholder}</option>}
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </div>
  );
}

export default function RelationshipsPage() {
  return <Suspense fallback={<Loading />}><Inner /></Suspense>;
}
