"use client";
import { useRef, useState, useTransition } from "react";
import { checkManualLinks, startManualSprint, type LinkCheck, type LinkState } from "@/app/actions";
import { MAX_LINKS, MIN_PASTE, SITE_LABEL } from "@/lib/job-links";

const NOTE: Record<LinkState, string> = {
  ok: "New: will be fetched and tailored",
  known: "Seen before without a resume: will be tailored now",
  paste: "This site can't be read automatically: paste the job description",
  tailored: "Already has a resume: skipped",
  pending: "Already in a running manual sprint: skipped",
  repeat: "Same job as a link above: skipped",
  invalid: "Not a web link: skipped",
};
const SKIPPED: LinkState[] = ["tailored", "pending", "repeat", "invalid"];

export function ManualSprintButton() {
  const ref = useRef<HTMLDialogElement>(null);
  const [raw, setRaw] = useState("");
  const [links, setLinks] = useState<LinkCheck[] | null>(null);
  const [jd, setJd] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ ok: boolean; message: string; url?: string } | null>(null);
  const [pending, start] = useTransition();
  const field = "notched-sm w-full border border-edge bg-abyss px-3 py-2 text-silver focus:border-violet";

  const send = (links ?? []).filter((l) => !SKIPPED.includes(l.state));
  const needText = send.filter((l) => l.state === "paste" && (jd[l.url] ?? "").trim().length < MIN_PASTE);
  const canSend = links !== null && send.length > 0 && send.length <= MAX_LINKS && needText.length === 0;

  const check = () =>
    start(async () => {
      setResult(null);
      const r = await checkManualLinks(raw.split(/\n/).map((l) => l.trim()).filter(Boolean));
      if (!r.ok) setResult({ ok: false, message: r.message ?? "Couldn't check the links" });
      setLinks(r.ok ? r.links : null);
    });

  return (
    <>
      <button
        onClick={() => { setResult(null); ref.current?.showModal(); }}
        className="notched-sm whitespace-nowrap border border-gold/40 bg-crypt-2 px-3 py-1.5 text-sm text-silver transition hover:border-gold/70"
      >
        Manual<span className="hidden sm:inline"> sprint</span>
      </button>
      <dialog ref={ref} className="notched m-auto w-[min(94vw,620px)] border border-edge bg-crypt p-0 text-silver backdrop:bg-black/70">
        <form
          className="space-y-5 p-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (!links) return check();
            start(async () => {
              const r = await startManualSprint(send.map((l) => ({ url: l.url, jd_text: jd[l.url] })));
              setResult(r);
              if (r.ok) { setRaw(""); setLinks(null); setJd({}); }
            });
          }}
        >
          <div>
            <p className="text-engraved text-xs text-ash">Jobs you found</p>
            <h2 className="text-engraved mt-1 text-xl">Manual sprint</h2>
          </div>
          <label className="block">
            <span className="text-sm text-ash">Job links, one per line</span>
            <textarea rows={4} className={`${field} mt-2 font-mono text-xs`} value={raw}
              placeholder={"https://www.linkedin.com/jobs/view/…\nhttps://job-boards.greenhouse.io/…\nhttps://www.indeed.com/viewjob?jk=…"}
              onChange={(e) => { setRaw(e.target.value); setLinks(null); }} />
            <span className="mt-1 block text-xs text-dim">
              LinkedIn, Greenhouse, Lever, Ashby and YC links are read automatically. Indeed, Glassdoor, Workday and company
              sites need the description pasted; their &ldquo;apply on company site&rdquo; link often works without it.
            </span>
          </label>

          {links && (
            <ul className="max-h-[45vh] space-y-3 overflow-y-auto pr-1">
              {links.map((l, i) => (
                <li key={`${l.url}-${i}`} className={`border-l-2 pl-3 ${SKIPPED.includes(l.state) ? "border-edge opacity-60" : l.state === "paste" ? "border-gold" : "border-mako"}`}>
                  <div className="flex items-center gap-2 text-xs">
                    {l.state !== "invalid" && <span className="notched-sm shrink-0 bg-crypt-3 px-1.5 py-0.5 text-ash">{SITE_LABEL[l.site]}</span>}
                    <span className="truncate font-mono text-dim" title={l.url}>{l.url}</span>
                  </div>
                  <p className="mt-1 text-xs text-ash">
                    {NOTE[l.state]}
                    {l.job && (
                      <> · {l.job.company} — {l.job.title}
                        {l.state === "tailored" && l.job.run_id && <> · <a className="underline" href={`/?run=${encodeURIComponent(l.job.run_id)}`}>open in War Room</a></>}
                      </>
                    )}
                  </p>
                  {l.state === "paste" && (
                    <textarea rows={4} className={`${field} mt-2 text-xs`} placeholder="Paste the whole job description here"
                      value={jd[l.url] ?? ""} onChange={(e) => setJd({ ...jd, [l.url]: e.target.value })} />
                  )}
                </li>
              ))}
            </ul>
          )}
          {links && send.length > MAX_LINKS && <p className="text-sm text-ember">At most {MAX_LINKS} links per manual sprint.</p>}

          {result && (
            <p className={`text-sm ${result.ok ? "text-mako" : "text-ember"}`}>
              {result.message}{" "}
              {result.url && <a className="underline" href={result.url} target="_blank" rel="noreferrer">Watch it run</a>}
            </p>
          )}
          <div className="flex items-center justify-end gap-2">
            {links && <span className="mr-auto text-xs text-dim">{send.length} to forge{needText.length ? `, ${needText.length} need a description` : ""}</span>}
            <button type="button" onClick={() => ref.current?.close()} className="px-3 py-2 text-sm text-ash hover:text-silver">Close</button>
            {links ? (
              <button disabled={pending || !canSend} className="notched-sm bg-violet-deep px-4 py-2 text-sm font-medium shadow-glow hover:bg-violet disabled:opacity-60">
                {pending ? "Summoning…" : `Forge ${send.length}`}
              </button>
            ) : (
              <button disabled={pending || !raw.trim()} className="notched-sm bg-violet-deep px-4 py-2 text-sm font-medium shadow-glow hover:bg-violet disabled:opacity-60">
                {pending ? "Checking…" : "Check links"}
              </button>
            )}
          </div>
        </form>
      </dialog>
    </>
  );
}
