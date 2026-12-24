"use client";
import { useState } from "react";
import { createClient } from "@/lib/supabase/client";

export function LoginForm() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [msg, setMsg] = useState("");
  return (
    <form
      className="space-y-4"
      onSubmit={async (e) => {
        e.preventDefault();
        setState("sending");
        const { error } = await createClient().auth.signInWithOtp({
          email,
          options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
        });
        if (error) {
          setState("error");
          setMsg(error.message);
        } else setState("sent");
      }}
    >
      <label className="block text-sm text-ash" htmlFor="email">Email</label>
      <input
        id="email"
        type="email"
        required
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        className="notched-sm w-full border border-edge bg-abyss px-3 py-2.5 text-silver placeholder:text-dim focus:border-violet"
      />
      <button
        disabled={state === "sending"}
        className="notched-sm w-full bg-violet-deep px-4 py-2.5 font-medium text-silver shadow-glow transition hover:bg-violet disabled:opacity-60"
      >
        {state === "sending" ? "Sending…" : "Send magic link"}
      </button>
      {state === "sent" && <p className="text-sm text-mako">Check your inbox. The link signs you in on this device.</p>}
      {state === "error" && <p className="text-sm text-ember">{msg}</p>}
    </form>
  );
}
