import { fitTier } from "@/lib/game";

const COLOR = { strong: "var(--color-mako)", good: "var(--color-violet)", stretch: "var(--color-gold)", weak: "var(--color-dim)" };

export function FitGauge({ fit, size = 52 }: { fit: number | null; size?: number }) {
  const tier = fitTier(fit);
  const r = 20;
  const arc = Math.PI * 1.5 * r; // 270° gauge
  const p = Math.max(0, Math.min(1, (fit ?? 0) / 100));
  return (
    <svg viewBox="0 0 48 48" width={size} height={size} role="img" aria-label={`Fit ${fit ?? "unscored"}, ${tier}`}>
      <circle cx="24" cy="24" r={r} fill="none" stroke="var(--color-crypt-3)" strokeWidth="4"
        strokeDasharray={`${arc} ${2 * Math.PI * r}`} transform="rotate(135 24 24)" strokeLinecap="round" />
      <circle cx="24" cy="24" r={r} fill="none" stroke={COLOR[tier]} strokeWidth="4"
        strokeDasharray={`${arc * p} ${2 * Math.PI * r}`} transform="rotate(135 24 24)" strokeLinecap="round"
        style={{ filter: `drop-shadow(0 0 4px ${COLOR[tier]})` }} />
      <text x="24" y="28" textAnchor="middle" fontSize="13" fontWeight="600" fontFamily="var(--font-jbm)" fill="var(--color-silver)">
        {fit ?? "–"}
      </text>
    </svg>
  );
}

export function TierPill({ fit }: { fit: number | null }) {
  const tier = fitTier(fit);
  const cls = {
    strong: "text-mako border-mako/40 bg-mako/10",
    good: "text-violet border-violet/40 bg-violet/10",
    stretch: "text-gold border-gold/40 bg-gold/10",
    weak: "text-ash border-edge bg-crypt-3",
  }[tier];
  return <span className={`notched-sm border px-2 py-0.5 text-[11px] uppercase tracking-wider ${cls}`}>{tier}</span>;
}
