"use client";
import { useEffect, useState } from "react";

type T = { id: number; text: string; tone: "xp" | "info" | "error" };

export function toast(text: string, tone: T["tone"] = "info") {
  window.dispatchEvent(new CustomEvent("jq:toast", { detail: { text, tone } }));
}

export function ToastHost() {
  const [items, setItems] = useState<T[]>([]);
  useEffect(() => {
    const on = (e: Event) => {
      const d = (e as CustomEvent).detail as Omit<T, "id">;
      const id = Date.now() + Math.random();
      setItems((xs) => [...xs, { id, ...d }]);
      setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 1800);
    };
    window.addEventListener("jq:toast", on);
    return () => window.removeEventListener("jq:toast", on);
  }, []);
  return (
    <div className="pointer-events-none fixed bottom-24 right-6 z-50 flex flex-col items-end gap-2 md:bottom-8" aria-live="polite">
      {items.map((t) => (
        <div key={t.id}
          className={`xp-rise notched-sm border px-3 py-1.5 font-mono text-sm ${
            t.tone === "xp" ? "border-gold/50 bg-crypt text-gold shadow-glow" : t.tone === "error" ? "border-ember/50 bg-crypt text-ember" : "border-edge bg-crypt text-silver"
          }`}>
          {t.text}
        </div>
      ))}
    </div>
  );
}
