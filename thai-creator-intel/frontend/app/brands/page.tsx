"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, qs, type BrandSummary, type Category, type Page } from "@/lib/api";
import { DataLabel, ErrorBox, Loading, PageHeader, Pagination } from "@/components/ui";

export default function BrandsPage() {
  const [data, setData] = useState<Page<BrandSummary> | null>(null);
  const [cats, setCats] = useState<Category[]>([]);
  const [q, setQ] = useState(""); const [cat, setCat] = useState(""); const [page, setPage] = useState(1);
  const [err, setErr] = useState<unknown>(null);
  const [form, setForm] = useState<{ brand_name: string; category_id: string; industry: string; website: string; country: string; description: string } | null>(null);

  const load = () => api<Page<BrandSummary>>(`/api/brands${qs({ q, category_id: cat, page, page_size: 25 })}`).then(setData).catch(setErr);
  useEffect(() => {
    api<Category[]>("/api/categories?kind=brand").then(setCats).catch(() => {});
    const initial = new URLSearchParams(window.location.search).get("q");
    if (initial) setQ(initial);
  }, []);
  useEffect(() => { load(); }, [q, cat, page]); // eslint-disable-line react-hooks/exhaustive-deps

  async function save(e: React.FormEvent) {
    e.preventDefault(); if (!form) return; setErr(null);
    try {
      await api("/api/brands", { method: "POST", body: JSON.stringify({ ...form, category_id: form.category_id ? Number(form.category_id) : null, website: form.website || null }) });
      setForm(null); load();
    } catch (x) { setErr(x); }
  }

  return (
    <div>
      <PageHeader title="Brand Database" subtitle="Brands with their documented creator relationships"
        actions={<button className="btn" onClick={() => setForm(form ? null : { brand_name: "", category_id: "", industry: "", website: "", country: "Thailand", description: "" })}>{form ? "Close" : "+ Add brand"}</button>} />
      <ErrorBox error={err} />
      {form && (
        <form onSubmit={save} className="card mb-4 grid gap-3 sm:grid-cols-3">
          <div><label className="label">Brand name *</label><input className="input" required value={form.brand_name} onChange={(e) => setForm({ ...form, brand_name: e.target.value })} /></div>
          <div><label className="label">Category</label><select className="input" value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}><option value="">—</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          <div><label className="label">Industry</label><input className="input" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></div>
          <div><label className="label">Official website</label><input className="input" type="url" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} placeholder="https://" /></div>
          <div><label className="label">Country</label><input className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} /></div>
          <div className="sm:col-span-3"><label className="label">Description</label><textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div><button className="btn">Save brand</button></div>
        </form>
      )}
      <div className="card mb-4 grid gap-3 sm:grid-cols-3">
        <div className="sm:col-span-2"><label className="label">Search brands</label><input className="input" type="search" defaultValue={q} key={q} placeholder="Brand name, industry, @handle…" onKeyDown={(e) => { if (e.key === "Enter") { setPage(1); setQ((e.target as HTMLInputElement).value); } }} onBlur={(e) => { setPage(1); setQ(e.target.value); }} /></div>
        <div><label className="label">Category</label><select className="input" value={cat} onChange={(e) => { setPage(1); setCat(e.target.value); }}><option value="">Any</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
      </div>
      {!data && !err && <Loading />}
      {data && (
        <div className="card overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50"><tr><th>Brand</th><th>Category</th><th>Industry</th><th>Country</th><th className="text-center">Collabs</th><th className="text-center">Follows</th><th className="text-center">Wishlist</th><th className="text-center">Mentions</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50">
                    <td><Link href={`/brands/${b.id}`} className="flex items-center gap-2 font-medium hover:text-indigo-700">{b.brand_name} <DataLabel label={b.data_label} /></Link></td>
                    <td className="text-slate-600">{b.category || "—"}</td><td className="text-slate-600">{b.industry || "—"}</td><td className="text-slate-600">{b.country || "—"}</td>
                    {(["collaborated", "follows", "wishlist", "mentioned"] as const).map((k) => <td key={k} className="text-center tabular-nums">{b.relationship_counts[k] || "—"}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </div>
      )}
    </div>
  );
}
