"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { authEnabled, supabase } from "@/lib/supabase";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"signin" | "signup" | "reset">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  if (!authEnabled || !supabase)
    return (
      <Shell>
        <p className="text-sm text-slate-600">Logins are not switched on — the app is running in local development mode where you are automatically the Super Admin.</p>
        <Link href="/" className="btn mt-4 w-full">Open the dashboard</Link>
      </Shell>
    );

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      if (mode === "signin") {
        if (email.includes("@")) {
          const { error } = await supabase!.auth.signInWithPassword({ email, password });
          if (error) throw error;
        } else {
          // Username (e.g. "Linko"): the server looks up the email privately and checks the password.
          const t = await api<{ access_token: string; refresh_token: string }>("/api/public/login", {
            method: "POST", body: JSON.stringify({ username: email.trim(), password }) });
          const { error } = await supabase!.auth.setSession(t);
          if (error) throw error;
        }
        router.replace("/");
      } else if (mode === "signup") {
        const { error } = await supabase!.auth.signUp({ email, password, options: { emailRedirectTo: `${window.location.origin}/login` } });
        if (error) throw error;
        setMsg({ ok: true, text: "Check your email to confirm your address, then sign in. An administrator must invite you before you can see data." });
      } else {
        const { error } = await supabase!.auth.resetPasswordForEmail(email, { redirectTo: `${window.location.origin}/login` });
        if (error) throw error;
        setMsg({ ok: true, text: "If that email has an account, a reset link is on its way." });
      }
    } catch (x) {
      setMsg({ ok: false, text: x instanceof Error ? x.message : String(x) });
    } finally { setBusy(false); }
  }

  return (
    <Shell>
      <form onSubmit={submit} className="space-y-3">
        <div><label className="label">{mode === "signin" ? "Username or email" : "Email"}</label>
          <input className="input" type={mode === "signin" ? "text" : "email"} required autoCapitalize="none" autoComplete={mode === "signin" ? "username" : "email"} value={email} onChange={(e) => setEmail(e.target.value)} /></div>
        {mode !== "reset" && <div><label className="label">Password</label><input className="input" type="password" required minLength={mode === "signup" ? 6 : 1} autoComplete={mode === "signup" ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} /></div>}
        {msg && <div className={`rounded-lg p-2 text-sm ${msg.ok ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}>{msg.text}</div>}
        <button className="btn w-full" disabled={busy}>{busy ? "Please wait…" : mode === "signin" ? "Sign in" : mode === "signup" ? "Create account" : "Send reset link"}</button>
      </form>
      <div className="mt-4 flex justify-between text-xs text-indigo-600">
        {mode !== "signin" ? <button onClick={() => setMode("signin")}>Back to sign in</button> : <button onClick={() => setMode("signup")}>Create an account</button>}
        {mode === "signin" && <button onClick={() => setMode("reset")}>Forgot password?</button>}
      </div>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto mt-16 max-w-sm">
      <div className="mb-6 text-center">
        <div className="text-lg font-bold text-indigo-700">THAI CREATOR</div>
        <div className="text-sm text-slate-500">Intelligence Platform</div>
      </div>
      <div className="card">{children}</div>
      <p className="mt-4 text-center text-xs text-slate-400">
        <Link href="/privacy" className="hover:underline">Privacy notice</Link> · <Link href="/submit" className="hover:underline">Are you a creator? Submit your profile</Link>
      </p>
    </div>
  );
}
