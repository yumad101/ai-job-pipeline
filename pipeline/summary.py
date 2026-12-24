"""SUMMARY.md + jobs.json for a run."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from statistics import median


def _fit_label(s) -> str:
    if s is None:
        return "–"
    return "strong" if s >= 85 else "good" if s >= 70 else "stretch" if s >= 50 else "weak"


def closed_line(closed: list[dict], days: int = 7) -> str | None:
    """`closed before applying: 3 this week · median 2d from found to closed`, or None when nothing closed."""
    if not closed:
        return None
    gaps = [(datetime.fromisoformat(j["closed_at"]) - datetime.fromisoformat(j["first_seen_at"])).total_seconds() / 86400
            for j in closed if j.get("first_seen_at") and j.get("closed_at")]
    span = "this week" if days == 7 else f"in {days} days"
    line = f"closed before applying: {len(closed)} {span}"
    return line + (f" · median {median(gaps):.0f}d from found to closed" if gaps else "")


def write_summary(outdir: Path, run: dict, tailored: list[dict], overflow: list[dict], dropped: list[dict],
                  dups: list[dict], unscored: list[dict], closed: str | None = None, over_page: list[str] | None = None) -> Path:
    L = [f"# Job run {run['id']}", "",
         f"Fetched {run['fetched']} · new after dedupe {run['deduped']} · passed prefilter {run['prefiltered']} · "
         f"scored {run['scored']} · tailored {run['tailored']} · overflow {run['overflow_count']}", ""]
    st = (run.get("source_stats") or {}).get("settings")
    if st:
        loc = "any" if st.get("loc") in (None, "any") else ", ".join(st["loc"])
        L += [f"**Run settings:** max {st['max']} · min {st['min']} · mode {st['mode']} · locations {loc} · "
              f"lookback {st['lookback_hours']} h", ""]
    sel = (run.get("source_stats") or {}).get("selection") or {}
    if sel.get("shortfall"):
        L += [f"**Short of min by {sel['shortfall']}:** not enough jobs at fit {st.get('fit_floor', 40)}+ in new postings "
              "plus the 14-day backlog.", ""]
    if over_page:
        L += ["**Over one page after all trims (PDF kept, check by hand):** " + "; ".join(over_page), ""]
    if closed:
        L += [f"**Postings that closed on you:** {closed}", ""]
    if run.get("errors"):
        L += ["**Source notes:** " + "; ".join(str(e) for e in run["errors"][:12]), ""]

    L += ["## Tailored (apply to these)", "", "| # | Fit | Company | Role | Location | Pay | Cover letter | Apply | Files |", "|---|---|---|---|---|---|---|---|---|"]
    for i, j in enumerate(tailored, 1):
        pay = f"${j['salary_min']:,}" if j.get("salary_min") else "–"
        if j.get("salary_max"):
            pay += f"–${j['salary_max']:,}"
        cl = j.get("requires_cover_letter", "no")
        files = j.get("resume_path", "")
        if j.get("cover_letter_path"):
            files += f", {j['cover_letter_path']}"
        bk = " (backlog)" if j.get("from_backlog") else ""
        L.append(f"| {i} | {j.get('fit_score')} {_fit_label(j.get('fit_score'))} | {j['company']}{bk} | {j['title']} | "
                 f"{j.get('location','')} | {pay} | {cl} | [apply]({j.get('apply_url') or j.get('url')}) | {files} |")
    for j in tailored:
        L += ["", f"### {j['company']} — {j['title']}",
              f"- Why: {'; '.join(j.get('fit_reasons') or [])}",
              f"- Watch out: {'; '.join(j.get('caveats') or []) or 'nothing flagged'}",
              f"- Tailoring: {j.get('tailoring_notes','')}"]

    L += ["", f"## Overflow: {len(overflow)} more good fits (not tailored, apply on your own)", ""]
    if overflow:
        L += ["| Fit | Company | Role | Location | Link |", "|---|---|---|---|---|"]
        for j in overflow:
            L.append(f"| {j.get('fit_score')} | {j['company']} | {j['title']} | {j.get('location','')} | [open]({j.get('apply_url') or j.get('url')}) |")
    else:
        L.append("None today.")

    if unscored:
        L += ["", f"## Not scored ({len(unscored)}; over the scoring cap, lowest prescore)", ""]
        L += [f"- {j['company']} — {j['title']} ({j.get('location','')}) {j.get('url','')}" for j in unscored[:40]]

    L += ["", f"## Dropped by rules ({len(dropped)})", ""]
    by_reason: dict[str, int] = {}
    for d in dropped:
        by_reason[d["reason"]] = by_reason.get(d["reason"], 0) + 1
    L += [f"- {k}: {v}" for k, v in sorted(by_reason.items(), key=lambda x: -x[1])]
    L += ["", f"## Duplicates skipped ({len(dups)})", ""]
    by_m: dict[str, int] = {}
    for d in dups:
        by_m[d["method"]] = by_m.get(d["method"], 0) + 1
    L += [f"- {k}: {v}" for k, v in by_m.items()]
    L += ["", "## Rules", "- Every bullet and skill comes from the master; only selection and order change.",
          "- Leadership appears only when the posting asks for leadership/event/people-management experience.",
          "- Nothing was submitted; apply links open the company's own portal."]
    p = outdir / "SUMMARY.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p
