// Single-series bar chart: thin bars, 4px rounded tops, 2px gaps, hover tooltip per bar, and a table view.
export function Bars({
  data, label, unit = "", height = 160,
}: { data: { key: string; label: string; value: number }[]; label: string; unit?: string; height?: number }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  const ticks = [...new Set([0, Math.ceil(max / 2), max])];
  return (
    <figure>
      <figcaption className="sr-only">{label}</figcaption>
      <div className="relative flex gap-2" style={{ height }}>
        <div className="flex w-6 flex-col justify-between text-right font-mono text-[10px] text-dim" aria-hidden>
          {[...ticks].reverse().map((t) => <span key={t}>{t}</span>)}
        </div>
        <div className="relative flex flex-1 items-end gap-[2px] border-b border-edge">
          {[0.5, 1].map((f) => (
            <div key={f} className="pointer-events-none absolute inset-x-0 border-t border-edge/40" style={{ bottom: `${f * 100}%` }} />
          ))}
          {data.map((d) => (
            <div key={d.key} className="group relative flex h-full flex-1 items-end justify-center" tabIndex={0}
              aria-label={`${d.label}: ${d.value}${unit}`}>
              <div className="w-full max-w-7 rounded-t-[4px] bg-violet/80 transition group-hover:bg-violet group-focus:bg-violet"
                style={{ height: `${(d.value / max) * 100}%`, minHeight: d.value ? 2 : 0 }} />
              <div className="pointer-events-none absolute bottom-full z-10 mb-2 hidden whitespace-nowrap border border-edge bg-crypt-2 px-2 py-1 text-xs text-silver group-hover:block group-focus:block">
                <span className="text-ash">{d.label}</span> <span className="font-mono">{d.value}{unit}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="ml-8 mt-1.5 flex gap-[2px] text-[10px] text-dim" aria-hidden>
        {data.map((d, i) => (
          <span key={d.key} className="flex flex-1 justify-center overflow-visible whitespace-nowrap">
            {data.length <= 12 || i % Math.ceil(data.length / 7) === 0 ? d.label : ""}
          </span>
        ))}
      </div>
      <details className="mt-3 text-xs text-ash">
        <summary className="cursor-pointer hover:text-silver">Table view</summary>
        <table className="mt-2 w-full max-w-sm text-left">
          <tbody>
            {data.map((d) => (
              <tr key={d.key} className="border-b border-edge/50"><td className="py-1">{d.label}</td><td className="py-1 text-right font-mono text-silver">{d.value}{unit}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

export function Stat({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="notched border border-edge bg-crypt/80 px-5 py-4">
      <p className="text-engraved text-[10px] text-ash">{label}</p>
      <p className="mt-1 font-mono text-3xl text-silver">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-dim">{sub}</p>}
    </div>
  );
}
