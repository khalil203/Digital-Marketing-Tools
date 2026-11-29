"use client";
import { useEffect, useState } from "react";
import { api, type BrandSummary, type CreatorSummary, type Page, type Relationship } from "@/lib/api";
import RelationshipCard from "@/components/RelationshipCard";
import { ErrorBox, Loading, PageHeader, REL_META, humanize } from "@/components/ui";

interface Finding { id: number; source_url: string; page_title: string | null; brand_id: number; brand_name: string; creator_id: number | null;
  creator_name: string | null; suggested_type: string; suggested_evidence_type: string; suggested_collaboration_kind: string | null;
  excerpt: string; signals: string[]; method: string; status: string }
interface Submission { id: number; name: string; business_email: string; platform: string; username: string; follower_count: number | null;
  province: string | null; category: string | null; bio: string | null; wishlist_brands: string | null; created_at: string;
  past_collaborations: { brand: string; proof_url: string; kind: string }[] | null }

const TABS = [["queue", "Verification queue"], ["research", "Web research"], ["submissions", "Creator submissions"]] as const;

export default function BrandIntelligence() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("queue");
  return (
    <div>
      <PageHeader title="Brand Intelligence" subtitle="Find public evidence, review it, and turn only verified findings into relationships" />
      <div className="mb-4 flex gap-1 border-b border-slate-200">
        {TABS.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === k ? "border-indigo-600 font-semibold text-indigo-700" : "border-transparent text-slate-500"}`}>{l}</button>)}
      </div>
      {tab === "queue" && <Queue />}
      {tab === "research" && <Research />}
      {tab === "submissions" && <Submissions />}
    </div>
  );
}

function Queue() {
  const [data, setData] = useState<{ relationships: Relationship[]; pending_findings: number } | null>(null);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { api<{ relationships: Relationship[]; pending_findings: number }>("/api/verification-queue").then(setData).catch(setErr); }, []);
  if (err) return <ErrorBox error={err} />;
  if (!data) return <Loading />;
  return (
    <div className="space-y-2">
      <p className="text-sm text-slate-600">{data.relationships.length} relationship(s) waiting for human review · {data.pending_findings} research finding(s) pending in the Web research tab.</p>
      {data.relationships.length === 0 && <div className="card text-center text-sm text-slate-400">Nothing to review. 🎉</div>}
      {data.relationships.map((r) => <RelationshipCard key={r.id} r={r} show="both"
        onChange={(u) => setData({ ...data, relationships: data.relationships.map((x) => (x.id === u.id ? u : x)).filter((x) => ["needs_review", "unverified"].includes(x.verification_status)) })} />)}
    </div>
  );
}

function Research() {
  const [url, setUrl] = useState("");
  const [creatorId, setCreatorId] = useState("");
  const [useAi, setUseAi] = useState(false);
  const [creators, setCreators] = useState<CreatorSummary[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api<{ items: Finding[] }>("/api/research/findings").then((d) => setFindings(d.items)).catch(setErr);
  useEffect(() => { load(); api<Page<CreatorSummary>>("/api/creators?page_size=100&sort=name").then((d) => setCreators(d.items)).catch(() => {}); }, []);

  async function fetchPage(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(null); setMsg("");
    try {
      const r = await api<{ message: string }>("/api/research/fetch", { method: "POST", body: JSON.stringify({ url, creator_id: creatorId ? Number(creatorId) : null, use_ai: useAi }) });
      setMsg(r.message); setUrl(""); load();
    } catch (x) { setErr(x); } finally { setBusy(false); }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={fetchPage} className="card grid gap-3 md:grid-cols-[2fr_1fr_auto_auto] md:items-end">
        <div><label className="label">Public page URL (press release, interview, article, creator portfolio)</label><input className="input" type="url" required value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" /></div>
        <div><label className="label">About which creator? (optional)</label>
          <select className="input" value={creatorId} onChange={(e) => setCreatorId(e.target.value)}><option value="">Decide later</option>{creators.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} /> AI assist</label>
        <button className="btn" disabled={busy}>{busy ? "Reading…" : "Find brand mentions"}</button>
        <p className="text-xs text-slate-500 md:col-span-4">Only public pages. robots.txt is respected; social-media sites are not fetched automatically (use the official provider APIs or record evidence manually). Nothing becomes a relationship until you accept it.</p>
      </form>
      <ErrorBox error={err} />
      {msg && <div className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{msg}</div>}
      <h2 className="font-semibold">Pending findings ({findings.length})</h2>
      {findings.length === 0 && <div className="card text-center text-sm text-slate-400">No pending findings.</div>}
      {findings.map((f) => <FindingCard key={f.id} f={f} creators={creators} onDone={load} />)}
    </div>
  );
}

function FindingCard({ f, creators, onDone }: { f: Finding; creators: CreatorSummary[]; onDone: () => void }) {
  const [creatorId, setCreatorId] = useState(f.creator_id ? String(f.creator_id) : "");
  const [type, setType] = useState(f.suggested_type);
  const [err, setErr] = useState<unknown>(null);
  async function decide(decision: "accept" | "reject") {
    setErr(null);
    try {
      await api(`/api/research/findings/${f.id}/decision`, { method: "POST", body: JSON.stringify({ decision, creator_id: creatorId ? Number(creatorId) : null,
        relationship_type: type, confidence: type === "mentioned" ? 0.8 : 0.7, verification_status: type === "mentioned" ? "confirmed" : "needs_review",
        evidence_type: type === f.suggested_type ? f.suggested_evidence_type : type === "mentioned" ? "tag_or_mention" : type === "wishlist" ? "public_post_statement" : f.suggested_evidence_type }) });
      onDone();
    } catch (x) { setErr(x); }
  }
  return (
    <div className="card">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <b>{f.brand_name}</b><span className="rounded bg-slate-100 px-1.5 text-xs">suggested: {humanize(f.suggested_type)}{f.suggested_collaboration_kind ? ` · ${humanize(f.suggested_collaboration_kind)}` : ""}</span>
        <span className="text-xs text-slate-500">via {f.method}</span>
        <a href={f.source_url} target="_blank" rel="noopener noreferrer nofollow" className="text-xs text-indigo-600 hover:underline">{f.page_title || f.source_url} ↗</a>
      </div>
      <blockquote className="mt-2 border-l-2 border-slate-200 pl-3 text-sm text-slate-700">{f.excerpt}</blockquote>
      <ul className="mt-1 text-xs text-slate-500">{f.signals?.map((s) => <li key={s}>• {s}</li>)}</ul>
      <ErrorBox error={err} />
      <div className="mt-3 flex flex-wrap items-end gap-2 border-t border-slate-100 pt-3">
        <div><label className="label">Creator</label><select className="input" value={creatorId} onChange={(e) => setCreatorId(e.target.value)}><option value="">Choose…</option>{creators.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
        <div><label className="label">Record as</label><select className="input" value={type} onChange={(e) => setType(e.target.value)}>{["collaborated", "wishlist", "mentioned"].map((t) => <option key={t} value={t}>{REL_META[t].label}</option>)}</select></div>
        <button className="btn" onClick={() => decide("accept")}>Accept</button>
        <button className="btn-ghost text-rose-700" onClick={() => decide("reject")}>Reject</button>
      </div>
    </div>
  );
}

function Submissions() {
  const [items, setItems] = useState<Submission[] | null>(null);
  const [brands, setBrands] = useState<BrandSummary[]>([]);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<{ items: Submission[] }>("/api/submissions").then((d) => setItems(d.items)).catch(setErr);
  useEffect(() => { load(); api<Page<BrandSummary>>("/api/brands?page_size=100").then((d) => setBrands(d.items)).catch(() => {}); }, []);
  if (err) return <ErrorBox error={err} />;
  if (!items) return <Loading />;
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">Creators who submitted themselves through the public form (<a href="/submit" target="_blank" className="text-indigo-600 underline">/submit</a>). Share that link to discover nano and local creators.</p>
      {items.length === 0 && <div className="card text-center text-sm text-slate-400">No pending submissions.</div>}
      {items.map((s) => <SubmissionCard key={s.id} s={s} brands={brands} onDone={load} />)}
    </div>
  );
}

function SubmissionCard({ s, brands, onDone }: { s: Submission; brands: BrandSummary[]; onDone: () => void }) {
  const [wish, setWish] = useState<number[]>([]);
  const pcs = s.past_collaborations || [];
  const [keep, setKeep] = useState<number[]>(pcs.map((_, i) => i));
  const [err, setErr] = useState<unknown>(null);
  async function review(decision: "approve" | "reject") {
    try { await api(`/api/submissions/${s.id}/review`, { method: "POST", body: JSON.stringify({ decision, create_wishlist_for_brand_ids: wish, accept_collab_indexes: keep }) }); onDone(); }
    catch (x) { setErr(x); }
  }
  return (
    <div className="card text-sm">
      <div className="flex flex-wrap items-center gap-2"><b>{s.name}</b><span className="text-slate-500">{s.platform} @{s.username}</span>
        <span className="rounded bg-slate-100 px-1.5 text-xs">{s.follower_count?.toLocaleString() ?? "?"} followers (self-reported)</span>
        <span className="text-xs text-slate-500">{s.province} · {s.category}</span></div>
      {s.bio && <p className="mt-1 text-slate-600">{s.bio}</p>}
      <p className="mt-1 text-xs text-slate-500">Business email: {s.business_email}</p>
      {s.wishlist_brands && (
        <div className="mt-2 rounded bg-amber-50 p-2 text-xs">
          <div>Creator&apos;s own words — wants to work with: <b>{s.wishlist_brands}</b></div>
          <div className="mt-1">Match to brands in the database (creates wishlist relationships):</div>
          <div className="mt-1 flex flex-wrap gap-2">{brands.map((b) => (
            <label key={b.id} className="flex items-center gap-1"><input type="checkbox" checked={wish.includes(b.id)} onChange={(e) => setWish(e.target.checked ? [...wish, b.id] : wish.filter((x) => x !== b.id))} />{b.brand_name}</label>))}</div>
        </div>
      )}
      {pcs.length > 0 && (
        <div className="mt-2 rounded bg-indigo-50 p-2 text-xs">
          <div className="mb-1">Brands the creator says they worked with — open each proof link, untick any that don&apos;t check out:</div>
          <ul className="space-y-1">{pcs.map((p, i) => (
            <li key={i}><label className="flex flex-wrap items-center gap-2">
              <input type="checkbox" checked={keep.includes(i)} onChange={(e) => setKeep(e.target.checked ? [...keep, i] : keep.filter((x) => x !== i))} />
              <b>{p.brand}</b><span className="text-slate-500">{p.kind.replace(/_/g, " ")}</span>
              <a href={p.proof_url} target="_blank" rel="noopener noreferrer nofollow" className="text-indigo-600 underline">proof ↗</a>
            </label></li>))}</ul>
        </div>
      )}
      <ErrorBox error={err} />
      <div className="mt-3 flex gap-2"><button className="btn" onClick={() => review("approve")}>Approve & add</button><button className="btn-ghost text-rose-700" onClick={() => review("reject")}>Reject</button></div>
    </div>
  );
}
