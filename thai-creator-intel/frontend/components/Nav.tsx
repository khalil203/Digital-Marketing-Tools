"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { PUBLIC_PATHS, useMe } from "./AuthGate";
import { supabase } from "@/lib/supabase";

const NAV = [
  { href: "/", label: "Dashboard", icon: "▦" },
  { href: "/creators", label: "Creator Database", icon: "◉" },
  { href: "/discovery", label: "Creator Discovery", icon: "⌕" },
  { href: "/brands", label: "Brand Database", icon: "◆" },
  { href: "/relationships", label: "Brand Relationships", icon: "⇄" },
  { href: "/brand-intelligence", label: "Brand Intelligence", icon: "✦" },
  { href: "/campaigns", label: "Campaign Research", icon: "◎" },
  { href: "/opportunities", label: "Opportunities", icon: "↗" },
  { href: "/contacts", label: "Contact Database", icon: "✉" },
  { href: "/reports", label: "Reports", icon: "▤" },
  { href: "/providers", label: "Data Providers", icon: "⛁" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export default function Nav() {
  const path = usePathname();
  const router = useRouter();
  const me = useMe();
  if (PUBLIC_PATHS.some((p) => path.startsWith(p)) || path.startsWith("/portal")) return null;
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  const signOut = async () => { await supabase?.auth.signOut(); router.replace("/login"); };
  return (
    <>
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="border-b border-slate-100 px-5 py-4">
          <div className="text-sm font-bold tracking-tight text-indigo-700">THAI CREATOR</div>
          <div className="text-xs font-medium text-slate-500">Intelligence Platform</div>
        </div>
        <nav className="flex-1 overflow-y-auto p-2">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href}
              className={`mb-0.5 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm ${active(n.href) ? "bg-indigo-50 font-semibold text-indigo-700" : "text-slate-600 hover:bg-slate-50"}`}>
              <span className="w-4 text-center text-xs opacity-70">{n.icon}</span>{n.label}
            </Link>
          ))}
        </nav>
        <div className="border-t border-slate-100 p-3 text-[11px] text-slate-500">
          {me ? <div className="truncate">{me.email} · {me.role.replace("_", " ")}</div> : null}
          {supabase ? <button onClick={signOut} className="mt-1 text-indigo-600 hover:underline">Sign out</button> : <div className="text-slate-400">Local development mode</div>}
          <Link href="/privacy" className="mt-1 block text-slate-400 hover:underline">Privacy notice</Link>
        </div>
      </aside>
      <div className="sticky top-0 z-10 border-b border-slate-200 bg-white lg:hidden">
        <div className="flex items-center justify-between px-4 pt-3 text-sm font-bold text-indigo-700">
          <span>THAI CREATOR <span className="font-medium text-slate-500">Intelligence</span></span>
          {supabase && <button onClick={signOut} className="text-xs font-normal text-slate-500">Sign out</button>}
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 py-2">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href}
              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${active(n.href) ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600"}`}>{n.label}</Link>
          ))}
        </nav>
      </div>
    </>
  );
}
