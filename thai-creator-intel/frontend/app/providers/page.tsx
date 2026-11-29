"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ErrorBox, Loading, PageHeader, humanize } from "@/components/ui";

interface Check { status: string; answer: string | null; source: string | null }
interface Provider { name: string; display_name: string; website: string; requires_paid_plan: boolean; enabled: boolean; disabled_reason: string | null; credentials_present: boolean; permission_status: string; configuration_status: string; evaluation: Record<string, Check> }

const CHECK_STYLE: Record<string, string> = { verified: "text-emerald-700", unverified: "text-slate-400", assumed_no: "text-amber-700" };

export default function ProvidersPage() {
  const [list, setList] = useState<Provider[] | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = () => api<Provider[]>("/api/providers").then(setList).catch(setErr);
  useEffect(() => { load(); }, []);
  async function approve(name: string, status: string) {
    setErr(null);
    try { await api(`/api/providers/${name}/approval`, { method: "PUT", body: JSON.stringify({ permission_status: status }) }); load(); } catch (x) { setErr(x); }
  }

  return (
    <div>
      <PageHeader title="Data Providers" subtitle="Every provider is evaluated against its official documentation and contract before any money is spent" />
      <div className="mb-4 rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-600">
        No real provider is connected and no paid service has been activated. A checklist item turns green only when it has been confirmed, with the source recorded. Marketing claims are not enough.
      </div>
      <ErrorBox error={err} />
      {!list && !err && <Loading />}
      <div className="grid gap-4 xl:grid-cols-2">
        {list?.map((p) => (
          <div key={p.name} className="card">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-semibold">{p.display_name}</h2>
              <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${p.enabled ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>{p.enabled ? "Active" : "Disabled"}</span>
              <span className="text-xs text-slate-500">Approval: {humanize(p.permission_status)} · Config: {humanize(p.configuration_status)}{p.requires_paid_plan ? " · Paid plan likely" : ""}</span>
            </div>
            <a href={p.website} target="_blank" rel="noopener noreferrer" className="text-xs text-indigo-600 hover:underline">{p.website}</a>
            {p.disabled_reason && <p className="mt-1 text-xs text-amber-700">{p.disabled_reason}</p>}
            {p.name !== "mock" && (
              <div className="mt-2 flex flex-wrap gap-2">
                <span className={`text-xs ${p.credentials_present ? "text-emerald-700" : "text-slate-400"}`}>{p.credentials_present ? "✓ Credentials set" : "✕ No credentials in .env"}</span>
                {p.permission_status !== "approved"
                  ? <button className="btn-ghost px-2 py-0.5 text-xs" onClick={() => approve(p.name, "approved")}>Approve after review</button>
                  : <button className="btn-ghost px-2 py-0.5 text-xs" onClick={() => approve(p.name, "rejected")}>Revoke approval</button>}
              </div>
            )}
            <table className="mt-3 w-full table-fixed">
              <tbody className="divide-y divide-slate-100">
                {Object.entries(p.evaluation).map(([k, c]) => (
                  <tr key={k}>
                    <td className="w-2/5 py-1.5 text-xs text-slate-600">{humanize(k)}</td>
                    <td className={`break-words py-1.5 text-xs ${CHECK_STYLE[c.status] || "text-slate-500"}`}>
                      {c.answer ? <>{c.answer}{c.source && <div className="break-all text-[10px] text-slate-400">Source: {c.source}</div>}</> : humanize(c.status)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
    </div>
  );
}
