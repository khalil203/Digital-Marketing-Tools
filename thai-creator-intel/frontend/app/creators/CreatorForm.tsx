"use client";
import { useState } from "react";
import { api, type Category, type Province } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

export default function CreatorForm({ categories, provinces, onSaved }: { categories: Category[]; provinces: Province[]; onSaved: (id: number) => void }) {
  const [f, setF] = useState({ name: "", username: "", category_id: "", province: "", city: "", language: "th", biography: "",
    platform: "instagram", account: "", followers: "", data_label: "unverified" });
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const up = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      const body = {
        name: f.name, username: f.username || null, biography: f.biography || null,
        category_id: f.category_id ? Number(f.category_id) : null, province: f.province || null, city: f.city || null,
        language: f.language || null, data_label: f.data_label,
        social_accounts: f.account ? [{ platform: f.platform, username: f.account, is_primary: true,
          follower_count: f.followers ? Number(f.followers) : null, data_label: f.data_label, provider_source: "manual_entry" }] : [],
      };
      const c = await api<{ id: number }>("/api/creators", { method: "POST", body: JSON.stringify(body) });
      onSaved(c.id);
    } catch (e) { setErr(e); } finally { setBusy(false); }
  }

  return (
    <form onSubmit={save} className="card mb-4">
      <h2 className="mb-3 font-semibold">Add a creator</h2>
      <ErrorBox error={err} />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div><label className="label">Name *</label><input className="input" required value={f.name} onChange={up("name")} /></div>
        <div><label className="label">Main handle</label><input className="input" value={f.username} onChange={up("username")} placeholder="without @" /></div>
        <div><label className="label">Category</label>
          <select className="input" value={f.category_id} onChange={up("category_id")}><option value="">—</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
        <div><label className="label">Province</label>
          <select className="input" value={f.province} onChange={up("province")}><option value="">—</option>{provinces.map((p) => <option key={p.en} value={p.en}>{p.en} · {p.th}</option>)}</select></div>
        <div><label className="label">City / district</label><input className="input" value={f.city} onChange={up("city")} /></div>
        <div><label className="label">Language(s)</label><input className="input" value={f.language} onChange={up("language")} placeholder="th,en" /></div>
        <div><label className="label">Data label</label>
          <select className="input" value={f.data_label} onChange={up("data_label")}>{["unverified", "verified", "estimated", "mock"].map((d) => <option key={d}>{d}</option>)}</select></div>
        <div />
        <div><label className="label">Platform</label>
          <select className="input" value={f.platform} onChange={up("platform")}>{["instagram", "tiktok", "youtube", "facebook", "x"].map((p) => <option key={p}>{p}</option>)}</select></div>
        <div><label className="label">Account username on that platform</label><input className="input" value={f.account} onChange={up("account")} /></div>
        <div><label className="label">Follower count (as shown publicly)</label><input className="input" type="number" min={0} value={f.followers} onChange={up("followers")} /></div>
        <div className="sm:col-span-2 lg:col-span-4"><label className="label">Biography</label><textarea className="input" rows={2} value={f.biography} onChange={up("biography")} /></div>
      </div>
      <p className="mt-2 text-xs text-slate-500">Only public, professional information. Never enter private personal contact details or guess nationality.</p>
      <button className="btn mt-3" disabled={busy}>{busy ? "Saving…" : "Save creator"}</button>
    </form>
  );
}
