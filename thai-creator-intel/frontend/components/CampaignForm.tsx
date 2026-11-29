"use client";
import { useEffect, useState } from "react";
import { api, type BrandSummary, type Category, type Page, type Province } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

export interface Campaign { id: number; campaign_name: string; brand_id: number | null; brand_name: string | null; campaign_objective: string | null;
  product: string | null; target_audience: string | null; location: string | null; creator_category: string | null; min_followers: number | null;
  max_followers: number | null; budget: number | null; preferred_platforms: string[] | null; required_content: string | null;
  start_date: string | null; end_date: string | null; status: string; shortlist_count: number }

export function CampaignForm({ initial, onSaved }: { initial?: Campaign; onSaved: (id: number) => void }) {
  const [brands, setBrands] = useState<BrandSummary[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [provinces, setProvinces] = useState<Province[]>([]);
  const [err, setErr] = useState<unknown>(null);
  const [f, setF] = useState({
    campaign_name: initial?.campaign_name || "", brand_id: initial?.brand_id ? String(initial.brand_id) : "",
    campaign_objective: initial?.campaign_objective || "", product: initial?.product || "", target_audience: initial?.target_audience || "",
    location: initial?.location || "", creator_category: initial?.creator_category || "",
    min_followers: initial?.min_followers?.toString() || "", max_followers: initial?.max_followers?.toString() || "",
    budget: initial?.budget?.toString() || "", preferred_platforms: initial?.preferred_platforms || [] as string[],
    required_content: initial?.required_content || "", start_date: initial?.start_date || "", end_date: initial?.end_date || "",
    status: initial?.status || "draft" });
  useEffect(() => {
    api<Page<BrandSummary>>("/api/brands?page_size=100").then((d) => setBrands(d.items)).catch(() => {});
    api<Category[]>("/api/categories?kind=creator").then(setCats).catch(() => {});
    api<{ provinces: Province[]; regions: string[] }>("/api/reference/provinces").then((d) => setProvinces(d.provinces)).catch(() => {});
  }, []);
  const up = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  const num = (v: string) => (v === "" ? null : Number(v));

  async function save(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    const body = { ...f, brand_id: num(f.brand_id), min_followers: num(f.min_followers), max_followers: num(f.max_followers), budget: num(f.budget),
      start_date: f.start_date || null, end_date: f.end_date || null, location: f.location || null, creator_category: f.creator_category || null };
    try {
      const c = await api<Campaign>(initial ? `/api/campaigns/${initial.id}` : "/api/campaigns", { method: initial ? "PUT" : "POST", body: JSON.stringify(body) });
      onSaved(c.id);
    } catch (x) { setErr(x); }
  }
  return (
    <form onSubmit={save} className="card mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <div className="sm:col-span-2 lg:col-span-4"><ErrorBox error={err} /></div>
      <div className="sm:col-span-2"><label className="label">Campaign name *</label><input className="input" required value={f.campaign_name} onChange={up("campaign_name")} /></div>
      <div><label className="label">Brand</label><select className="input" value={f.brand_id} onChange={up("brand_id")}><option value="">—</option>{brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}</select></div>
      <div><label className="label">Status</label><select className="input" value={f.status} onChange={up("status")}>{["draft", "active", "completed", "cancelled"].map((s) => <option key={s}>{s}</option>)}</select></div>
      <div><label className="label">Creator category</label><select className="input" value={f.creator_category} onChange={up("creator_category")}><option value="">Any</option>{cats.map((c) => <option key={c.id}>{c.name}</option>)}</select></div>
      <div><label className="label">Location</label><select className="input" value={f.location} onChange={up("location")}><option value="">Nationwide</option>
        {["Bangkok", "Central", "Northern", "Northeastern", "Eastern", "Western", "Southern"].map((r) => <option key={r} value={r}>Region: {r}</option>)}
        {provinces.map((p) => <option key={p.en} value={p.en}>{p.en} · {p.th}</option>)}</select></div>
      <div><label className="label">Min followers</label><input className="input" type="number" min={0} value={f.min_followers} onChange={up("min_followers")} /></div>
      <div><label className="label">Max followers</label><input className="input" type="number" min={0} value={f.max_followers} onChange={up("max_followers")} /></div>
      <div><label className="label">Budget (THB)</label><input className="input" type="number" min={0} value={f.budget} onChange={up("budget")} /></div>
      <div><label className="label">Start date</label><input className="input" type="date" value={f.start_date} onChange={up("start_date")} /></div>
      <div><label className="label">End date</label><input className="input" type="date" value={f.end_date} onChange={up("end_date")} /></div>
      <div><label className="label">Product</label><input className="input" value={f.product} onChange={up("product")} /></div>
      <div className="sm:col-span-2 lg:col-span-4"><label className="label">Preferred platforms</label>
        <div className="flex flex-wrap gap-3 text-sm">{[["instagram", "Instagram"], ["tiktok", "TikTok"], ["youtube", "YouTube"], ["facebook", "Facebook"], ["x", "X"]].map(([v, l]) => (
          <label key={v} className="flex items-center gap-1"><input type="checkbox" checked={f.preferred_platforms.includes(v)}
            onChange={(e) => setF({ ...f, preferred_platforms: e.target.checked ? [...f.preferred_platforms, v] : f.preferred_platforms.filter((x) => x !== v) })} />{l}</label>))}</div></div>
      <div className="sm:col-span-2"><label className="label">Objective</label><textarea className="input" rows={2} value={f.campaign_objective} onChange={up("campaign_objective")} /></div>
      <div className="sm:col-span-2"><label className="label">Target audience</label><textarea className="input" rows={2} value={f.target_audience} onChange={up("target_audience")} /></div>
      <div className="sm:col-span-2 lg:col-span-4"><label className="label">Required content</label><input className="input" value={f.required_content} onChange={up("required_content")} placeholder="e.g. 1 Reel + 3 Stories" /></div>
      <div><button className="btn">{initial ? "Save changes" : "Create & find creators"}</button></div>
    </form>
  );
}
