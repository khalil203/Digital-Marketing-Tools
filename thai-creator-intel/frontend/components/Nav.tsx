"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Dashboard", icon: "▦" },
  { href: "/creators", label: "Creator Database", icon: "◉" },
  { href: "/discovery", label: "Creator Discovery", icon: "⌕" },
  { href: "/brands", label: "Brand Database", icon: "◆" },
  { href: "/relationships", label: "Brand Relationships", icon: "⇄" },
  { href: "/brand-intelligence", label: "Brand Intelligence", icon: "✦", soon: true },
  { href: "/campaigns", label: "Campaign Research", icon: "◎", soon: true },
  { href: "/opportunities", label: "Opportunities", icon: "↗", soon: true },
  { href: "/contacts", label: "Contact Database", icon: "✉", soon: true },
  { href: "/reports", label: "Reports", icon: "▤", soon: true },
  { href: "/providers", label: "Data Providers", icon: "⛁" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export default function Nav() {
  const path = usePathname();
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  return (
    <>
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="border-b border-slate-100 px-5 py-4">
          <div className="text-sm font-bold tracking-tight text-indigo-700">THAI CREATOR</div>
          <div className="text-xs font-medium text-slate-500">Intelligence Platform</div>
        </div>
        <nav className="flex-1 overflow-y-auto p-2">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href}
              className={`mb-0.5 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm ${active(n.href) ? "bg-indigo-50 font-semibold text-indigo-700" : "text-slate-600 hover:bg-slate-50"}`}>
              <span className="w-4 text-center text-xs opacity-70">{n.icon}</span>
              <span className="flex-1">{n.label}</span>
              {n.soon && <span className="rounded bg-slate-100 px-1 text-[9px] font-semibold uppercase text-slate-400">Soon</span>}
            </Link>
          ))}
        </nav>
        <div className="border-t border-slate-100 p-3 text-[11px] text-slate-400">Phase 1 MVP · development mode</div>
      </aside>
      {/* Mobile top bar */}
      <div className="sticky top-0 z-10 border-b border-slate-200 bg-white lg:hidden">
        <div className="px-4 pt-3 text-sm font-bold text-indigo-700">THAI CREATOR <span className="font-medium text-slate-500">Intelligence</span></div>
        <nav className="flex gap-1 overflow-x-auto px-2 py-2">
          {NAV.filter((n) => !n.soon).map((n) => (
            <Link key={n.href} href={n.href}
              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${active(n.href) ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600"}`}>
              {n.label}
            </Link>
          ))}
        </nav>
      </div>
    </>
  );
}
