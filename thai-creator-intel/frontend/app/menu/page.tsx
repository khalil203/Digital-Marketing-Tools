"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { NAV } from "@/components/Nav";
import InstallButton from "@/components/InstallButton";
import { useMe } from "@/components/AuthGate";
import { supabase } from "@/lib/supabase";

export default function MenuPage() {
  const me = useMe();
  const router = useRouter();
  return (
    <div className="mx-auto max-w-md space-y-4">
      <h1 className="text-xl font-bold">Menu</h1>
      <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white">
        {NAV.map((n) => (
          <li key={n.href}><Link href={n.href} className="flex min-h-12 items-center gap-3 px-4 text-sm hover:bg-slate-50">
            <span aria-hidden="true" className="w-5 text-center text-slate-400">{n.icon}</span>{n.label}</Link></li>
        ))}
      </ul>
      <InstallButton big />
      <div className="text-center text-xs text-slate-500">
        {me && <p>{me.email} · {me.role.replace("_", " ")}</p>}
        {supabase && <button className="mt-2 text-indigo-600" onClick={async () => { await supabase!.auth.signOut(); router.replace("/login"); }}>Sign out</button>}
        <p className="mt-2"><Link href="/privacy" className="hover:underline">Privacy notice</Link></p>
      </div>
    </div>
  );
}
