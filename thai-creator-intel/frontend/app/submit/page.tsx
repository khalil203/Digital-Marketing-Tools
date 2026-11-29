"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Province } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

const KINDS = [["sponsored_content", "Sponsored post / video · โพสต์สปอนเซอร์"], ["paid_partnership", "Paid partnership · พาร์ทเนอร์แบบจ่ายเงิน"],
  ["brand_ambassador", "Brand ambassador · แบรนด์แอมบาสเดอร์"], ["gifted_product", "Gifted product · ได้รับสินค้าฟรี"],
  ["affiliate", "Affiliate · แอฟฟิลิเอต"], ["event_attendance", "Event · งานอีเวนต์"], ["campaign", "Campaign · แคมเปญ"]];
type Collab = { brand: string; proof_url: string; kind: string };

const CATEGORIES = ["Food and beverages", "Beauty", "Skincare", "Fashion", "Travel", "Lifestyle", "Fitness", "Health and wellness",
  "Technology", "Gaming", "Education", "Entertainment", "Restaurants", "Hotels", "Automotive", "Finance", "Other"];

export default function SubmitPage() {
  const [provinces, setProvinces] = useState<Province[]>([]);
  const [f, setF] = useState({ name: "", business_email: "", platform: "instagram", username: "", follower_count: "", province: "",
    category: "", language: "th", bio: "", wishlist_brands: "", consent: false, website: "" });
  const [collabs, setCollabs] = useState<Collab[]>([]);
  const setC = (i: number, k: keyof Collab, v: string) => setCollabs(collabs.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { api<{ provinces: Province[] }>("/api/reference/provinces").then((d) => setProvinces(d.provinces)).catch(() => {}); }, []);
  const up = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setF({ ...f, [k]: e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value });

  async function send(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    try {
      await api("/api/public/submissions", { method: "POST", body: JSON.stringify({ ...f,
        follower_count: f.follower_count ? Number(f.follower_count) : null, province: f.province || null,
        category: f.category || null, website: f.website || null,
        past_collaborations: collabs.filter((c) => c.brand.trim() && c.proof_url.trim()) }) });
      setDone(true);
    } catch (x) { setErr(x); }
  }

  if (done) return (
    <div className="mx-auto mt-16 max-w-md card text-center">
      <div className="text-3xl">🎉</div>
      <h1 className="mt-2 text-lg font-semibold">ขอบคุณค่ะ / Thank you!</h1>
      <p className="mt-1 text-sm text-slate-600">Our team will review your profile. We&apos;ll contact you on your business email if a campaign fits.</p>
    </div>
  );

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-bold">Are you a creator in Thailand?</h1>
      <p className="mt-1 text-sm text-slate-600">คุณเป็นครีเอเตอร์ในประเทศไทยใช่ไหม? ส่งโปรไฟล์ของคุณเพื่อรับโอกาสร่วมงานกับแบรนด์ — every size welcome, including nano and local creators.</p>
      <form onSubmit={send} className="card mt-4 grid gap-3 sm:grid-cols-2">
        <ErrorBox error={err} />
        <div><label className="label">Name / ชื่อ *</label><input className="input" required value={f.name} onChange={up("name")} /></div>
        <div><label className="label">Business email / อีเมลสำหรับงาน *</label><input className="input" type="email" required value={f.business_email} onChange={up("business_email")} /></div>
        <div><label className="label">Main platform *</label>
          <select className="input" value={f.platform} onChange={up("platform")}>{[["instagram", "Instagram"], ["tiktok", "TikTok"], ["youtube", "YouTube"], ["facebook", "Facebook"], ["x", "X"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
        <div><label className="label">Username *</label><input className="input" required value={f.username} onChange={up("username")} placeholder="@yourname" /></div>
        <div><label className="label">Followers (approx.)</label><input className="input" type="number" min={0} value={f.follower_count} onChange={up("follower_count")} /></div>
        <div><label className="label">Province / จังหวัด</label>
          <select className="input" value={f.province} onChange={up("province")}><option value="">—</option>{provinces.map((p) => <option key={p.en} value={p.en}>{p.th} · {p.en}</option>)}</select></div>
        <div><label className="label">Content category</label>
          <select className="input" value={f.category} onChange={up("category")}><option value="">—</option>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></div>
        <div><label className="label">Language(s)</label><input className="input" value={f.language} onChange={up("language")} placeholder="th,en" /></div>
        <div className="sm:col-span-2"><label className="label">About your content</label><textarea className="input" rows={3} maxLength={2000} value={f.bio} onChange={up("bio")} /></div>
        <div className="sm:col-span-2"><label className="label">Brands you would love to work with (optional) / แบรนด์ที่อยากร่วมงานด้วย</label><input className="input" maxLength={1000} value={f.wishlist_brands} onChange={up("wishlist_brands")} /></div>
        <fieldset className="sm:col-span-2 rounded-lg border border-slate-200 p-3">
          <legend className="px-1 text-sm font-medium">Brands you have worked with (optional) / แบรนด์ที่เคยร่วมงาน</legend>
          <p className="mb-2 text-xs text-slate-500">Add a link to the post or announcement as proof. Our team checks each one before it appears. · ใส่ลิงก์โพสต์เป็นหลักฐาน ทีมงานจะตรวจสอบก่อนแสดงผล</p>
          {collabs.map((c, i) => (
            <div key={i} className="mb-2 grid gap-2 rounded-md bg-slate-50 p-2 sm:grid-cols-[1fr_1.4fr_1fr_auto]">
              <div><label htmlFor={`cb-${i}`} className="sr-only">Brand name</label><input id={`cb-${i}`} className="input" placeholder="Brand name" maxLength={200} value={c.brand} onChange={(e) => setC(i, "brand", e.target.value)} /></div>
              <div><label htmlFor={`cu-${i}`} className="sr-only">Proof link</label><input id={`cu-${i}`} className="input" type="url" inputMode="url" placeholder="https://… link to the post" value={c.proof_url} onChange={(e) => setC(i, "proof_url", e.target.value)} /></div>
              <div><label htmlFor={`ck-${i}`} className="sr-only">Type of work</label><select id={`ck-${i}`} className="input" value={c.kind} onChange={(e) => setC(i, "kind", e.target.value)}>{KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
              <button type="button" className="btn-ghost" aria-label={`Remove brand ${i + 1}`} onClick={() => setCollabs(collabs.filter((_, j) => j !== i))}>✕</button>
            </div>
          ))}
          {collabs.length < 20 && <button type="button" className="btn-ghost text-sm" onClick={() => setCollabs([...collabs, { brand: "", proof_url: "", kind: "sponsored_content" }])}>+ Add a brand · เพิ่มแบรนด์</button>}
        </fieldset>
        <input type="text" name="website" tabIndex={-1} autoComplete="off" className="hidden" value={f.website} onChange={up("website")} aria-hidden />
        <label className="flex gap-2 text-sm sm:col-span-2">
          <input type="checkbox" required checked={f.consent} onChange={up("consent")} className="mt-1" />
          <span>I agree that my profile information is stored and used to match me with brand campaigns, as described in the <Link href="/privacy" className="text-indigo-600 underline" target="_blank">privacy notice</Link>. I can withdraw at any time.</span>
        </label>
        <div className="sm:col-span-2"><button className="btn" disabled={!f.consent}>Submit my profile</button></div>
      </form>
    </div>
  );
}
