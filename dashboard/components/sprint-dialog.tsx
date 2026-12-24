"use client";
import { useRef, useState, useTransition } from "react";
import { startSprint, type SprintInput } from "@/app/actions";

export function SprintButton() {
  const ref = useRef<HTMLDialogElement>(null);
  const [v, setV] = useState<SprintInput>({ max: 10, min: 0, mode: "", loc: "", lookback: 26 });
  const [result, setResult] = useState<{ ok: boolean; message: string; url?: string } | null>(null);
  const [pending, start] = useTransition();
  const field = "notched-sm w-full border border-edge bg-abyss px-3 py-2 text-silver focus:border-violet";
  return (
    <>
      <button
        onClick={() => { setResult(null); ref.current?.showModal(); }}
        className="notched-sm whitespace-nowrap border border-violet/50 bg-violet-deep/40 px-3 py-1.5 text-sm text-silver shadow-glow transition hover:bg-violet-deep"
      >
        Summon<span className="hidden sm:inline"> sprint</span>
      </button>
      <dialog ref={ref} className="notched m-auto w-[min(92vw,440px)] border border-edge bg-crypt p-0 text-silver backdrop:bg-black/70">
        <form
          className="space-y-5 p-6"
          onSubmit={(e) => {
            e.preventDefault();
            start(async () => setResult(await startSprint(v)));
          }}
        >
          <div>
            <p className="text-engraved text-xs text-ash">Extra run</p>
            <h2 className="text-engraved mt-1 text-xl">Summon a sprint</h2>
          </div>
          <label className="block">
            <span className="flex justify-between text-sm text-ash">Most resumes <span className="font-mono text-silver">{v.max}</span></span>
            <input type="range" min={1} max={25} value={v.max} className="mt-2 w-full accent-[var(--color-violet)]"
              onChange={(e) => { const max = +e.target.value; setV({ ...v, max, min: Math.min(v.min, max) }); }} />
          </label>
          <label className="block">
            <span className="flex justify-between text-sm text-ash">At least <span className="font-mono text-silver">{v.min}</span></span>
            <input type="range" min={0} max={v.max} value={v.min} className="mt-2 w-full accent-[var(--color-gold)]"
              onChange={(e) => setV({ ...v, min: +e.target.value })} />
            <span className="mt-1 block text-xs text-dim">Tops up from scored-but-untailored jobs to reach this.</span>
          </label>
          <label className="block">
            <span className="text-sm text-ash">Locations</span>
            <input className={`${field} mt-2`} placeholder="any — or New York, Seattle, remote" value={v.loc}
              onChange={(e) => setV({ ...v, loc: e.target.value })} />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="text-sm text-ash">Source</span>
              <select className={`${field} mt-2`} value={v.mode} onChange={(e) => setV({ ...v, mode: e.target.value as SprintInput["mode"] })}>
                <option value="">Auto</option>
                <option value="fresh">New postings</option>
                <option value="backlog">Backlog only</option>
                <option value="both">Both</option>
              </select>
            </label>
            <label className="block">
              <span className="text-sm text-ash">Look back (h)</span>
              <input type="number" min={6} max={168} className={`${field} mt-2`} value={v.lookback}
                onChange={(e) => setV({ ...v, lookback: +e.target.value })} />
            </label>
          </div>
          {result && (
            <p className={`text-sm ${result.ok ? "text-mako" : "text-ember"}`}>
              {result.message}{" "}
              {result.url && <a className="underline" href={result.url} target="_blank" rel="noreferrer">Watch it run</a>}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => ref.current?.close()} className="px-3 py-2 text-sm text-ash hover:text-silver">Close</button>
            <button disabled={pending} className="notched-sm bg-violet-deep px-4 py-2 text-sm font-medium shadow-glow hover:bg-violet disabled:opacity-60">
              {pending ? "Summoning…" : "Summon"}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
