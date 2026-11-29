"use client";
import { useEffect, useState } from "react";
import { api, download, qs, type BrandSummary, type Category, type Page, type Province } from "@/lib/api";
import { ErrorBox, Loading, PageHeader } from "@/components/ui";

interface Report { kind: string; title: string; headers: string[]; rows: (string | number | null)[][]; note?: string }

export default function ReportsPage() {
  const [list, setList] = useState<{ kind: string; title: string }[]>([]);
  const [kind, setKind] = useState("market");
  const [f, setF] = useState({ date_from: "", date_to: "", category_id: "", province: "", platform: "", brand_id: "" });
  const [rep, setRep] = useState<Report | null>(null);
  const [cats, setCats] = useState<Category[]>([]); const [provinces, setProvinces] = useState<Province[]>([]); const [brands, setBrands] = useState<BrandSummary[]>([]);
  const [err, setErr] = useState<unknown>(null); const [busy, setBusy] = useState("");
  useEffect(() => {
    api<{ kind: string; title: string }[]>("/api/reports").then(setList).catch(setErr);
    api<Category[]>("/api/categories?kind=creator").then(setCats).catch(() => {});
    api<{ provinces: Province[] }>("/api/reference/provinces").then((d) => setProvinces(d.provinces)).catch(() => {});
    api<Page<BrandSummary>>("/api/brands?page_size=100").then((d) => setBrands(d.items)).catch(() => {});
  }, []);
  const query = qs(f);
  useEffect(() => { setRep(null); setErr(null); api<Report>(`/api/reports/${kind}${query}`).then(setRep).catch(setErr); }, [kind, query]);
  const up = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  async function dl(format: string, ai = false) {
    setBusy(format + ai); setErr(null);
    try { await download(`/api/reports/${kind}/export${query}${query ? "&" : "?"}format=${format}${ai ? "&with_ai_summary=true" : ""}`); } catch (x) { setErr(x); } finally { setBusy(""); }
  }
  const numeric = (i: number) => rep?.rows.some((r) => typeof r[i] === "number");
  const maxCol = rep && rep.headers.length > 2 ? 2 : 1;
  const max = rep ? Math.max(1, ...rep.rows.map((r) => (typeof r[maxCol] === "number" ? (r[maxCol] as number) : 0))) : 1;

  return (
    <div>
      <PageHeader title="Reports" subtitle="Every figure is computed from the database. Export to CSV, Excel or PDF."
        actions={<>
          <button className="btn-ghost" disabled={!!busy} onClick={() => dl("csv")}>⬇ CSV</button>
          <button className="btn-ghost" disabled={!!busy} onClick={() => dl("xlsx")}>⬇ Excel</button>
          <button className="btn-ghost" disabled={!!busy} onClick={() => dl("pdf")}>⬇ PDF</button>
          <button className="btn" disabled={!!busy} onClick={() => dl("pdf", true)}>{busy === "pdftrue" ? "Writing…" : "✦ PDF with AI summary"}</button>
        </>} />
      <div className="card mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        <div className="col-span-2 md:col-span-1 xl:col-span-1"><label className="label">Report</label><select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>{list.map((r) => <option key={r.kind} value={r.kind}>{r.title}</option>)}</select></div>
        <div><label className="label">Added from</label><input className="input" type="date" value={f.date_from} onChange={up("date_from")} /></div>
        <div><label className="label">Added to</label><input className="input" type="date" value={f.date_to} onChange={up("date_to")} /></div>
        <div><label className="label">Category</label><select className="input" value={f.category_id} onChange={up("category_id")}><option value="">Any</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
        <div><label className="label">Province</label><select className="input" value={f.province} onChange={up("province")}><option value="">Any</option>{provinces.map((p) => <option key={p.en} value={p.en}>{p.en}</option>)}</select></div>
        <div><label className="label">Platform</label><select className="input" value={f.platform} onChange={up("platform")}><option value="">Any</option>{[["instagram", "Instagram"], ["tiktok", "TikTok"], ["youtube", "YouTube"], ["facebook", "Facebook"], ["x", "X"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
        <div><label className="label">Brand</label><select className="input" value={f.brand_id} onChange={up("brand_id")}><option value="">Any</option>{brands.map((b) => <option key={b.id} value={b.id}>{b.brand_name}</option>)}</select></div>
      </div>
      <ErrorBox error={err} />
      {!rep && !err && <Loading />}
      {rep && (
        <div className="card overflow-x-auto p-0">
          <div className="px-4 pt-3"><h2 className="font-semibold">{rep.title}</h2>{rep.note && <p className="text-xs text-violet-700">{rep.note}</p>}</div>
          <table className="mt-2 w-full">
            <thead className="border-y border-slate-100 bg-slate-50"><tr>{rep.headers.map((h, i) => <th key={h} className={numeric(i) ? "text-right" : ""}>{h}</th>)}{rep.headers.length > 2 && <th />}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rep.rows.length === 0 && <tr><td colSpan={rep.headers.length + 1} className="py-8 text-center text-slate-400">No data for these filters.</td></tr>}
              {rep.rows.map((r, i) => (
                <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "text-right tabular-nums" : ""}>{typeof v === "number" ? v.toLocaleString() : v ?? "—"}</td>)}
                  {rep.headers.length > 2 && <td className="w-40">{typeof r[maxCol] === "number" && <div className="h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-indigo-500" style={{ width: `${((r[maxCol] as number) / max) * 100}%` }} /></div>}</td>}
                </tr>))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
