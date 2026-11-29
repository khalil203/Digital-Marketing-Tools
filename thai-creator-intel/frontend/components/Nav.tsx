"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { PUBLIC_PATHS, useMe } from "./AuthGate";
import InstallButton from "./InstallButton";
import { supabase } from "@/lib/supabase";

export const NAV = [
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

const TABS = [
  { href: "/", label: "Home", icon: "▦" },
  { href: "/creators", label: "Creators", icon: "◉" },
  { href: "/brands", label: "Brands", icon: "◆" },
  { href: "/campaigns", label: "Campaigns", icon: "◎" },
  { href: "/menu", label: "Menu", icon: "☰" },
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
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="border-b border-slate-100 px-5 py-4">
          <div className="text-sm font-bold text-indigo-700">THAI CREATOR</div>
          <div className="text-xs font-medium text-slate-500">Intelligence Platform</div>
        </div>
        <nav aria-label="Main" className="flex-1 overflow-y-auto p-2">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} aria-current={active(n.href) ? "page" : undefined}
              className={`mb-0.5 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm ${active(n.href) ? "bg-indigo-50 font-semibold text-indigo-700" : "text-slate-600 hover:bg-slate-50"}`}>
              <span aria-hidden="true" className="w-4 text-center text-xs opacity-70">{n.icon}</span>{n.label}
            </Link>
          ))}
        </nav>
        <div className="space-y-1 border-t border-slate-100 p-3 text-xs text-slate-500">
          <InstallButton />
          {me && <div className="truncate">{me.email} · {me.role.replace("_", " ")}</div>}
          {supabase ? <button onClick={signOut} className="text-indigo-600 hover:underline">Sign out</button> : <div>Local development mode</div>}
          <Link href="/privacy" className="block hover:underline">Privacy notice</Link>
        </div>
      </aside>

      {/* Phone / tablet: slim top bar + bottom tab bar */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/95 px-4 pb-2 pt-[max(0.5rem,env(safe-area-inset-top))] backdrop-blur lg:hidden">
        <span className="text-sm font-bold text-indigo-700">THAI CREATOR <span className="font-medium text-slate-500">Intel</span></span>
        <Link href="/creators" aria-label="Search creators" className="rounded-full p-2 text-slate-600 hover:bg-slate-100">⌕</Link>
      </header>
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden">
        {TABS.map((t) => (
          <Link key={t.href} href={t.href} aria-current={active(t.href) ? "page" : undefined}
            className={`flex min-h-14 flex-col items-center justify-center gap-0.5 text-[11px] ${active(t.href) ? "font-semibold text-indigo-700" : "text-slate-500"}`}>
            <span aria-hidden="true" className="text-base leading-none">{t.icon}</span>{t.label}
          </Link>
        ))}
      </nav>
    </>
  );
}
