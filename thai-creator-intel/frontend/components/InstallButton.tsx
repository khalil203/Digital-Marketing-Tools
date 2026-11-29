"use client";
import { useEffect, useState } from "react";

interface BIPEvent extends Event { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> }

/** "Install app" — Chrome/Edge/Android use the native prompt; iPhone/iPad get Share → Add to Home Screen. */
export default function InstallButton({ big = false }: { big?: boolean }) {
  const [evt, setEvt] = useState<BIPEvent | null>(null);
  const [installed, setInstalled] = useState(false);
  const [ios, setIos] = useState(false);
  const [help, setHelp] = useState(false);

  useEffect(() => {
    setInstalled(window.matchMedia("(display-mode: standalone)").matches || (navigator as unknown as { standalone?: boolean }).standalone === true);
    setIos(/iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1));
    const on = (e: Event) => { e.preventDefault(); setEvt(e as BIPEvent); };
    const done = () => setInstalled(true);
    window.addEventListener("beforeinstallprompt", on);
    window.addEventListener("appinstalled", done);
    return () => { window.removeEventListener("beforeinstallprompt", on); window.removeEventListener("appinstalled", done); };
  }, []);

  if (installed || (!evt && !ios)) return null;
  const cls = big ? "btn w-full" : "text-indigo-600 hover:underline";
  return (
    <div>
      <button className={cls} onClick={async () => { if (evt) { await evt.prompt(); setEvt(null); } else setHelp(!help); }}
        aria-expanded={ios ? help : undefined}>⬇ Install app</button>
      {help && <p role="status" className="mt-1 text-xs text-slate-600">On iPhone/iPad: tap <b>Share</b> (□↑) in Safari, then <b>Add to Home Screen</b>.</p>}
    </div>
  );
}
