"use client";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { authEnabled, supabase } from "@/lib/supabase";

export const PUBLIC_PATHS = ["/login", "/privacy", "/submit"];

export interface Me { id: string; email: string; role: string }
const MeContext = createContext<Me | null>(null);
export const useMe = () => useContext(MeContext);

/** Redirects to /login when Supabase Auth is configured and nobody is signed in. */
export default function AuthGate({ children }: { children: ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const isPublic = PUBLIC_PATHS.some((p) => path.startsWith(p));
  const [me, setMe] = useState<Me | null>(null);
  const [state, setState] = useState<"checking" | "ok" | "no-access">(isPublic ? "ok" : "checking");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (isPublic) { setState("ok"); return; }
    (async () => {
      if (authEnabled && supabase) {
        const { data } = await supabase.auth.getSession();
        if (!data.session) { router.replace("/login"); return; }
      }
      try {
        const m = await api<Me>("/api/me");
        setMe(m);
        if (m.role === "creator" && !path.startsWith("/portal")) { router.replace("/portal"); return; }
        setState("ok");
      } catch (e) {
        setMsg(e instanceof Error ? e.message : String(e));
        setState("no-access");
      }
    })();
  }, [path, isPublic, router]);

  if (state === "checking") return <div className="p-10 text-center text-sm text-slate-400">Checking your access…</div>;
  if (state === "no-access")
    return (
      <div className="mx-auto mt-20 max-w-md rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold">No access yet</h1>
        <p className="mt-2 text-sm text-slate-600">{msg}</p>
        {supabase && <button className="btn mt-4" onClick={async () => { await supabase!.auth.signOut(); router.replace("/login"); }}>Sign out</button>}
      </div>
    );
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>;
}
