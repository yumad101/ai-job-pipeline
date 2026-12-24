"""CLI for the daily pipeline. See CLAUDE.md for the order of operations."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import config
from . import runctx
from .config import OUT, WORK, ensure_dirs, load_prefs, since_utc
from .models import JobCandidate, slugify

RAW = WORK / "candidates_raw.json"
NEW = WORK / "candidates_new.json"
DUPS = WORK / "duplicates.json"
CANDS = WORK / "candidates.json"
DROPPED = WORK / "dropped.json"
UNSCORED = WORK / "unscored.json"
DECISIONS = WORK / "decisions.json"
BUILT = WORK / "built.json"
STATS = WORK / "stats.json"
SELECTED = WORK / "selected.json"
MANUAL_LOG = WORK / "manual.json"


def _dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _stats() -> dict:
    return _load(STATS) if STATS.exists() else {"started_at": runctx.current()["started_at"], "errors": []}


def cmd_start(a) -> None:
    ctx = runctx.start(max_=a.max, min_=a.min, mode=a.mode, loc=a.loc, lookback=a.lookback_hours, manual=a.manual)
    s = ctx["settings"]
    if s["mode"] == runctx.MANUAL:
        print(f"run {ctx['run_id']} → {ctx['outdir']}")
        print(f"settings: mode=manual request={s['manual']}: skip fetch/dedupe/prefilter/backlog; run `manual` next")
        return
    loc = "any" if s["loc"] in (None, "any") else ", ".join(s["loc"])
    print(f"run {ctx['run_id']} → {ctx['outdir']}")
    print(f"settings: max={s['max']} min={s['min']} mode={s['mode']} loc={loc} lookback_hours={s['lookback_hours']}")
    if s["mode"] == "backlog":
        print("mode=backlog: skip fetch/dedupe/prefilter; run `backlog` next")


def cmd_backlog(a) -> None:
    """Add already-scored, untailored jobs from the store as `prescored` candidates."""
    from .store import FileStore, get_store
    s = runctx.settings()
    if s["mode"] == "fresh":
        print("mode=fresh: backlog not used")
        return
    need = s["max"] if s["mode"] == "backlog" else s["min"]
    if need <= 0:
        print("min=0: backlog not needed")
        return
    try:
        rows = get_store().backlog(days=14, min_fit=s["fit_floor"], limit=need + 10)
    except Exception as e:
        print(f"store unreachable ({e}); using state file", file=sys.stderr)
        rows = FileStore().backlog(days=14, min_fit=s["fit_floor"], limit=need + 10)
    cands = _load(CANDS) if (CANDS.exists() and s["mode"] == "both") else []
    have = {c["id"] for c in cands}
    added = 0
    for r in rows:
        if r["id"] in have:
            continue
        r = {k: v for k, v in r.items() if v is not None}
        r["jd_text"] = (r.get("jd_text") or r.get("jd_excerpt") or "")[:7000]
        r["prescored"] = True
        cands.append(r)
        added += 1
    _dump(CANDS, cands)
    st = _stats(); st["backlog_added"] = added; _dump(STATS, st)
    print(f"backlog: added {added} already-scored jobs (fit >= {s['fit_floor']}, last 14 days) → {CANDS}")
    for r in rows[:need + 10]:
        print(f"  {r.get('fit_score')} {r.get('company')} — {r.get('title')}")


def _score_maps(cands: list[dict], dec: dict) -> tuple[dict, dict]:
    scores = {x["id"]: x.get("fit_score") for x in dec.get("scores", [])}
    fresh = {c["id"]: scores.get(c["id"]) for c in cands if not c.get("prescored") and c["id"] in scores}
    back = {c["id"]: c.get("fit_score") for c in cands if c.get("prescored")}
    return fresh, back


def cmd_select(a) -> None:
    """After scoring: decide which jobs get tailored, from the run's max/min/mode."""
    s = runctx.settings()
    cands = _load(CANDS) if CANDS.exists() else []
    dec = _load(DECISIONS) if DECISIONS.exists() else {"scores": []}
    if _apply_meta(cands, dec):
        _dump(CANDS, cands)
    fresh, back = _score_maps(cands, dec)
    unscored = [c["id"] for c in cands if not c.get("prescored") and c["id"] not in fresh]
    if unscored:
        print(f"WARNING: {len(unscored)} fresh candidates have no score in decisions.json: {unscored[:5]}", file=sys.stderr)
    picked, info = runctx.select(fresh, back, s)
    by_id = {c["id"]: c for c in cands}
    _dump(SELECTED, {"ids": picked, **info})
    st = _stats(); st["selection"] = info; _dump(STATS, st)
    print(f"tailor these {len(picked)} (max={s['max']} min={s['min']} mode={s['mode']}; "
          f"{info['from_fresh']} fresh, {info['from_backlog']} backlog"
          f"{'; SHORT by ' + str(info['shortfall']) if info['shortfall'] else ''}):")
    for i in picked:
        c = by_id[i]
        f = fresh.get(i, back.get(i))
        print(f"  {i} | {f} | {c['company']} — {c['title']}{' [backlog]' if c.get('prescored') else ''}")


def _apply_meta(cands: list[dict], dec: dict) -> bool:
    """Manual sprint: fill company/title/location that the link didn't give (pasted descriptions, board slugs)
    from the `meta` Claude wrote while scoring, before build names folders and files after them."""
    meta = {x["id"]: x.get("meta") or {} for x in dec.get("scores", [])}
    changed = False
    for c in cands:
        for f in c.get("needs_meta") or []:
            v = str(meta.get(c["id"], {}).get(f) or "").strip()
            if v:
                c[f] = v
                changed = True
        if c.get("needs_meta"):
            missing = [f for f in ("company", "title") if not c.get(f)]
            if missing:
                print(f"WARNING: {c['id']} still has no {', '.join(missing)}; add `meta` to its score", file=sys.stderr)
            jc = JobCandidate.from_dict(c)
            c.update(company_slug=jc.company_slug, canonical_key=jc.canonical_key)
    return changed


def _manual_dupes(fetched: list[tuple[dict, JobCandidate, list[str]]], known: list[dict]) -> list[tuple]:
    """(link, candidate, needs, match_id, method) per link; match_id None = new job. Each link is checked against
    the store on its own, then against the links before it. Links without a company or title yet (pasted
    descriptions) can't use the company|title|location key, so they match on id and JD only."""
    from .dedupe import dedupe
    by_hash = {k["jd_hash"]: k["id"] for k in known if k.get("jd_hash")}
    known_ids = {k["id"] for k in known}
    seen: dict[str, str] = {}
    out = []
    for link, c, need in fetched:
        partial = bool({"company", "title"} & set(need))
        m: tuple = (None, None)
        if not partial:
            dups = dedupe([c], known)[1]
            if dups:
                m = (dups[0]["matched_job_id"], dups[0]["method"])
        elif c.id in known_ids:
            m = (c.id, "source_id")
        elif c.jd_hash in by_hash:
            m = (by_hash[c.jd_hash], "jd_hash")
        keys = [c.id, c.jd_hash] + ([] if partial else [c.canonical_key])
        if m[0] is None:
            hit = next((seen[k] for k in keys if k in seen), None)
            if hit:
                m = (hit, "batch")
        for k in keys:
            seen.setdefault(k, c.id)
        out.append((link, c, need, *m))
    return out


def cmd_manual(a) -> None:
    """Manual sprint: turn the links pasted in the dashboard into candidates. Every new link is kept (no hard
    rules); a link to a known job without a resume reuses that job; a job that already has a resume is skipped."""
    from .cover_letter import detect
    from .prefilter import judge, prescore, years_required
    from .sources.http import jitter, session
    from .sources.manual import fetch_one
    from .store import FileStore, get_store
    s = runctx.settings()
    if s["mode"] != runctx.MANUAL:
        sys.exit("not a manual run: start with `start --manual <request_id>`")
    store = get_store()
    links = store.manual_links(s["manual"])
    prefs = load_prefs()
    sess = session()
    log, fetched = [], []
    for i, link in enumerate(links):
        c, need, err = fetch_one(link, sess)
        if c is None:
            log.append({"link_id": link["id"], "url": link["url"], "status": "failed", "job_id": None, "note": err})
        else:
            fetched.append((link, c, need))
        if i < len(links) - 1:
            jitter(0.8, 1.6)
    try:
        known = store.known_recent(365)
    except Exception as e:
        print(f"store unreachable ({e}); falling back to state file", file=sys.stderr)
        known = FileStore().known_recent(365)
    known_by_id = {k["id"]: k for k in known}
    cands = []
    for link, c, need, match, method in _manual_dupes(fetched, known):
        entry = {"link_id": link["id"], "url": link["url"], "status": "pending", "job_id": c.id, "note": "new job"}
        d = c.to_dict()
        if match and method.startswith("batch"):
            entry.update(status="duplicate", job_id=match, note="same job as another link in this sprint")
        elif match:
            k = known_by_id.get(match, {})
            if k.get("tailored"):
                entry.update(status="duplicate", job_id=match, note=f"already has a resume (status {k.get('status')})")
            else:                     # known but never tailored: tailor that row in place
                src, sid = match.split(":", 1)
                d.update(id=match, source=src, source_id=sid, first_seen_at=k.get("first_seen_at"))
                entry.update(job_id=match, note=f"seen before ({method}), tailoring it now")
        log.append(entry)
        if entry["status"] != "pending":
            continue
        v = judge(c, prefs)
        d.update(prescore=prescore(c), years_required=years_required(c.jd_text) if c.jd_text else None,
                 requires_cover_letter=detect(c.jd_text), jd_text=c.jd_text[:7000],
                 needs_meta=need, manual_link_id=link["id"],
                 prefilter_note=(v.reason or None) if "title" not in need else None)
        cands.append(d)
    runctx.update_settings(max=max(1, min(runctx.HARD_MAX, len(cands))))
    stats = _stats()
    stats.update(manual_links=len(links), fetched=len(fetched), deduped=len(cands), prefiltered=len(cands),
                 to_score=len(cands))
    stats.setdefault("errors", []).extend(e["note"] for e in log if e["status"] == "failed")
    _dump(CANDS, cands)
    _dump(MANUAL_LOG, log)
    _dump(STATS, stats)
    print(f"manual sprint: {len(links)} links → {len(cands)} to score and tailor, "
          f"{sum(e['status'] == 'duplicate' for e in log)} duplicates, {sum(e['status'] == 'failed' for e in log)} failed → {CANDS}")
    for e in log:
        print(f"  {e['status']:9} {e['url']} | {e['note']}")
    if not cands:
        print("nothing to tailor: skip scoring/select/build and run `publish`")


def cmd_fetch(a) -> None:
    from .sources import adzuna, ats_boards, hn_hiring, linkedin_guest, yc
    prefs = load_prefs()
    since = since_utc(prefs)
    stats = _stats()
    stats["since"] = since.isoformat()
    cands: list[JobCandidate] = []
    sources = a.sources.split(",") if a.sources else ["ats", "linkedin", "hn", "yc", "adzuna"]
    for name in sources:
        try:
            if name == "ats":
                cands += ats_boards.fetch(prefs, since, stats)
            elif name == "linkedin":
                cands += linkedin_guest.fetch(prefs, since, stats)
            elif name == "hn" and prefs.get("hn_who_is_hiring"):
                cands += hn_hiring.fetch(prefs, since, stats)
            elif name == "yc" and prefs.get("yc_jobs"):
                cands += yc.fetch(prefs, since, stats)
            elif name == "adzuna" and prefs.get("adzuna"):
                cands += adzuna.fetch(prefs, since, stats)
        except Exception as e:  # one source must never kill the run
            stats.setdefault("errors", []).append(f"{name}: {type(e).__name__}: {e}")
        print(f"{name}: total so far {len(cands)}", file=sys.stderr)
    stats["fetched"] = len(cands)
    _dump(RAW, [c.to_dict() for c in cands])
    _dump(STATS, stats)
    print(f"fetched {len(cands)} → {RAW}")


def cmd_dedupe(a) -> None:
    from .dedupe import dedupe
    from .store import get_store
    cands = [JobCandidate.from_dict(d) for d in _load(RAW)]
    store = get_store()
    try:
        known = store.known_recent(90)
    except Exception as e:
        print(f"store unreachable ({e}); falling back to state file", file=sys.stderr)
        from .store import FileStore
        known = FileStore().known_recent(90)
    new, dups = dedupe(cands, known)
    stats = _stats()
    stats.update(known=len(known), deduped=len(new), duplicates=len(dups))
    _dump(NEW, [c.to_dict() for c in new])
    _dump(DUPS, dups)
    _dump(STATS, stats)
    print(f"{len(cands)} fetched, {len(known)} known, {len(dups)} duplicates, {len(new)} new → {NEW}")


def cmd_prefilter(a) -> None:
    from .cover_letter import detect
    from .prefilter import judge
    prefs = load_prefs()
    rows = _load(NEW)
    keep, dropped = [], []
    for d in rows:
        c = JobCandidate.from_dict(d)
        v = judge(c, prefs)
        if v.keep:
            d.update(prescore=v.prescore, years_required=v.years_required, requires_cover_letter=detect(c.jd_text))
            keep.append(d)
        else:
            dropped.append({**{k: d[k] for k in ("id", "company", "title", "location", "url")}, "reason": v.reason})
    keep.sort(key=lambda d: -d["prescore"])
    cap = int(prefs.get("max_candidates_for_scoring", 60))
    unscored = keep[cap:]
    keep = keep[:cap]
    for d in keep:                       # keep Claude's context small
        d["jd_text"] = d["jd_text"][:7000]
    stats = _stats()
    stats.update(prefiltered=len(keep) + len(unscored), to_score=len(keep), dropped=len(dropped))
    _dump(CANDS, keep)
    _dump(DROPPED, dropped)
    _dump(UNSCORED, unscored)
    _dump(STATS, stats)
    print(f"{len(rows)} new → {len(keep)} to score, {len(unscored)} over cap, {len(dropped)} dropped → {CANDS}")


def cmd_library(a) -> None:
    from .resume_lib import load_library
    print(load_library().describe())


def cmd_heuristic(a) -> None:
    from .heuristic import decide
    from .resume_lib import load_library
    lib = load_library()
    prefs = load_prefs()
    cands = _load(CANDS)
    scores, tailored = [], []
    for c in cands:
        s, t = decide(c, lib)
        scores.append(s)
        tailored.append(t)
    scores = [x for x in scores if not next(c for c in cands if c["id"] == x["id"]).get("prescored")]
    fresh, back = _score_maps(cands, {"scores": scores})
    picked, _ = runctx.select(fresh, back, runctx.settings())
    top = set(picked)
    _dump(DECISIONS, {"scores": scores, "tailored": [t for t in tailored if t["id"] in top], "heuristic": True})
    print(f"heuristic decisions for {len(scores)} candidates, {len(top)} tailored → {DECISIONS}")


def _leadership_note(t: dict, r: dict) -> str:
    """Why leadership is or isn't on the page. Reads the original decision, since the trim loop may drop it."""
    lead = t.get("leadership")
    if not lead:
        return "omitted (JD does not ask for it)"
    if "leadership_section" in r.get("trims", []):
        return f"picked ({lead.get('reason')}), then trimmed for one page"
    return f"included ({lead.get('reason')})"


def _folder_name(i: int, c: dict) -> str:
    return f"{i:02d}_{slugify(c['company'], 24)}_{slugify(c['title'], 40)}".replace("-", "_")


def cmd_build(a) -> None:
    from .build import build_one
    from .cover_letter import render_markdown, render_tex
    from .build import compile_tex
    from .render import DecisionError, validate
    from .resume_lib import load_library
    import tempfile, shutil
    lib = load_library()
    prefs = load_prefs()
    cands = {c["id"]: c for c in _load(CANDS)}
    dec = _load(DECISIONS)
    scores = {s["id"]: s for s in dec.get("scores", [])}
    for c in cands.values():                 # backlog jobs carry their stored score
        if c.get("prescored") and c["id"] not in scores:
            scores[c["id"]] = {"id": c["id"], "fit_score": c.get("fit_score")}
    cap = runctx.settings()["max"]
    outdir = runctx.outdir()
    tailored_list = dec.get("tailored", [])
    if SELECTED.exists():
        sel = set(_load(SELECTED)["ids"])
        extra = [t["id"] for t in tailored_list if t["id"] not in sel]
        if extra:
            print(f"ignoring {len(extra)} tailored entries not chosen by `select`: {extra}", file=sys.stderr)
            tailored_list = [t for t in tailored_list if t["id"] in sel]
        missing = sel - {t["id"] for t in tailored_list}
        if missing:
            print(f"WARNING: selected but not tailored in decisions.json: {sorted(missing)}", file=sys.stderr)
    if len(tailored_list) > cap:
        print(f"decisions tailor {len(tailored_list)} > cap {cap}; keeping the top {cap} by fit", file=sys.stderr)
        tailored_list = sorted(tailored_list, key=lambda t: -scores.get(t["id"], {}).get("fit_score", 0))[:cap]
    # validate everything first so one bad decision does not leave a half-built folder
    problems = {}
    for t in tailored_list:
        if t["id"] not in cands:
            problems[t["id"]] = ["not in candidates.json"]
            continue
        pr = validate(t, lib)
        if pr:
            problems[t["id"]] = pr
    if problems:
        _dump(WORK / "decision_problems.json", problems)
        print("REJECTED decisions (fix work/decisions.json and rerun build):", file=sys.stderr)
        for k, v in problems.items():
            print(f"  {k}: " + "; ".join(v), file=sys.stderr)
        sys.exit(2)
    tailored_list.sort(key=lambda t: -scores.get(t["id"], {}).get("fit_score", 0))
    person = re.sub(r"[^A-Za-z0-9]+", "_", (prefs.get("candidate") or {}).get("name") or "Candidate").strip("_")
    built = []
    for i, t in enumerate(tailored_list, 1):
        c = cands[t["id"]]
        folder = outdir / _folder_name(i, c)
        name = f"{person}_Resume_{slugify(c['company'], 24).replace('-', '_')}"
        r = build_one(t, lib, prefs, folder, name)
        notes = t.get("notes", "")
        if c.get("prescored"):
            notes = f"from backlog (first seen {str(c.get('first_seen_at', ''))[:10]}) | " + notes
        if r["trims"]:
            notes += f" | trimmed for one page: {', '.join(r['trims'])}"
        if r["over_one_page"]:
            notes += f" | OVER ONE PAGE: {r['pages']} pages after all trims"
            print(f"WARNING: {c['company']} resume is {r['pages']} pages after all trims; kept, flagged over_one_page", file=sys.stderr)
        notes += " | Leadership: " + _leadership_note(t, r)
        (folder / "Job_Description.md").write_text(
            f"# {c['company']} — {c['title']}\n\n{c.get('location','')} · posted {c.get('posted_at')} · {c.get('applicants','')}\n\n"
            f"Posting: {c.get('url')}\nApply: {c.get('apply_url')}\n\n---\n\n{c.get('jd_text','')}\n", encoding="utf-8")
        cl_path = None
        if t.get("cover_letter"):
            cand = prefs["candidate"]
            md = render_markdown(t["cover_letter"], c["company"], c["title"], cand)
            (folder / "Cover_Letter.md").write_text(md, encoding="utf-8")
            cl_path = str((folder / "Cover_Letter.md").relative_to(config.ROOT))
            with tempfile.TemporaryDirectory() as td:
                pdf, pages, _ = compile_tex(render_tex(t["cover_letter"], c["company"], cand), Path(td), "Cover_Letter")
                if pdf:
                    shutil.copy(pdf, folder / "Cover_Letter.pdf")
                    cl_path = str((folder / "Cover_Letter.pdf").relative_to(config.ROOT))
        res_path = folder / (name + (".pdf" if r["compiled"] else ".tex"))
        built.append({"id": t["id"], "folder": str(folder.relative_to(config.ROOT)),
                      "resume_path": str(res_path.relative_to(config.ROOT)), "compiled": r["compiled"],
                      "pages": r["pages"], "over_one_page": r["over_one_page"], "trims": r["trims"], "tailoring_notes": notes.strip(" |"),
                      "cover_letter_path": cl_path})
        print(f"[{i}] {c['company']} — {c['title']}: {'PDF ' + str(r['pages']) + 'p' if r['compiled'] else 'tex only'}"
              f"{' trims=' + ','.join(r['trims']) if r['trims'] else ''}")
    _dump(BUILT, built)
    over = [f"{cands[b['id']]['company']} ({b['pages']} pages)" for b in built if b["over_one_page"]]
    print(f"built {len(built)} → {outdir}" + (f"; OVER ONE PAGE after all trims: {', '.join(over)}" if over else ""))


def cmd_publish(a) -> None:
    from .store import get_store, upsert_sql
    from .summary import write_summary
    prefs = load_prefs()
    ctx = runctx.current()
    outdir = runctx.outdir()
    stats = _stats()
    cands = {c["id"]: c for c in _load(CANDS)}
    unscored = _load(UNSCORED) if UNSCORED.exists() else []
    dropped = _load(DROPPED) if DROPPED.exists() else []
    dups = _load(DUPS) if DUPS.exists() else []
    dec = _load(DECISIONS) if DECISIONS.exists() else {"scores": [], "tailored": []}
    built = {b["id"]: b for b in (_load(BUILT) if BUILT.exists() else [])}
    scores = {s["id"]: s for s in dec.get("scores", [])}
    now = datetime.now(timezone.utc).isoformat()
    run_id = ctx["run_id"]
    rows = []
    for cid, c in cands.items():
        b = built.get(cid)
        if c.get("prescored"):               # from the backlog: already stored; update only if tailored now
            if b:
                rows.append({**{k: v for k, v in c.items() if k != "prescored"}, "status": "queued", "run_id": run_id,
                             "tailored": True, "resume_path": b["resume_path"],
                             "cover_letter_path": b.get("cover_letter_path"), "tailoring_notes": b["tailoring_notes"],
                             "from_backlog": True})
            continue
        s = scores.get(cid, {})
        rows.append({**c, "first_seen_at": c.get("first_seen_at") or now, "status": "queued" if b else "new", "run_id": run_id,
                     "fit_score": s.get("fit_score"), "fit_reasons": s.get("reasons"), "caveats": s.get("caveats"),
                     "track": s.get("track"), "requires_cover_letter": s.get("requires_cover_letter") or c.get("requires_cover_letter", "no"),
                     "tailored": bool(b), "resume_path": b and b["resume_path"], "cover_letter_path": b and b.get("cover_letter_path"),
                     "tailoring_notes": b and b["tailoring_notes"]})
    for c in unscored:
        rows.append({**c, "first_seen_at": now, "status": "new", "run_id": run_id, "tailored": False})
    tailored = [r for r in rows if r["tailored"]]
    tailored.sort(key=lambda r: -(r.get("fit_score") or 0))
    thr = int(prefs.get("overflow_min_score", 65))
    overflow = sorted([r for r in rows if not r["tailored"] and (r.get("fit_score") or 0) >= thr],
                      key=lambda r: -(r.get("fit_score") or 0))
    run = {"id": run_id, "started_at": stats.get("started_at", now), "finished_at": now,
           "source_stats": {**{k: v for k, v in stats.items() if k not in ("errors",)}, "settings": ctx["settings"]},
           "fetched": stats.get("fetched", 0), "deduped": stats.get("deduped", 0),
           "prefiltered": stats.get("prefiltered", 0), "scored": len(scores), "tailored": len(tailored),
           "overflow_count": len(overflow), "errors": stats.get("errors", [])}
    db_rows = [{k: v for k, v in r.items() if k != "from_backlog"} for r in rows]
    store = get_store()
    try:
        store.insert_run(run)            # run row first: jobs.run_id references runs.id
        store.upsert_jobs(db_rows)
        store.insert_duplicates([{"job_id": d["job_id"], "matched_job_id": d["matched_job_id"], "method": d["method"]} for d in dups])
        print(f"stored {len(rows)} jobs via {type(store).__name__}")
        if type(store).__name__ == "FileStore":   # no Supabase keys in this environment: hand SQL to the connector
            (outdir / "upsert.sql").write_text(upsert_sql(db_rows, run), encoding="utf-8")
            print(f"no SUPABASE_URL/SUPABASE_SERVICE_KEY; writing upsert.sql → {outdir / 'upsert.sql'} "
                  "(apply it with the Supabase connector's execute_sql)")
    except Exception as e:
        print(f"store write failed ({e}); writing upsert.sql", file=sys.stderr)
        (outdir / "upsert.sql").write_text(upsert_sql(db_rows, run), encoding="utf-8")
        from .store import FileStore
        FileStore().upsert_jobs(db_rows)
        FileStore().insert_run(run)
    if hasattr(store, "upload"):                # PDFs to the private Storage bucket for the dashboard
        n = 0
        for b in built.values():
            for rel in filter(None, (b.get("resume_path"), b.get("cover_letter_path"))):
                try:
                    store.upload(config.ROOT / rel, rel); n += 1
                except Exception as e:
                    print(f"storage upload failed for {rel}: {e}", file=sys.stderr)
        print(f"uploaded {n} files to storage bucket 'resumes'")
    _dump(outdir / "jobs.json", {"run": run, "tailored": tailored, "overflow": overflow, "all": rows})
    closed = None
    if hasattr(store, "closed_jobs"):           # postings the user marked "Closed" in Job Quest (closed before they applied)
        try:
            from .summary import closed_line
            closed = closed_line(store.closed_jobs())
        except Exception as e:
            print(f"closed-postings count failed: {e}", file=sys.stderr)
    if closed:
        print(closed)
    p = write_summary(outdir, run, tailored, overflow, dropped, dups, unscored, closed,
                      over_page=[f"{cands[b['id']]['company']} ({b['pages']} pages)" for b in built.values()
                                 if b.get("over_one_page") and b["id"] in cands])
    if ctx["settings"].get("mode") == runctx.MANUAL:
        _publish_manual_links(store, run_id, built, p)
    print(f"summary → {p}")


def _publish_manual_links(store, run_id: str, built: dict, summary: Path) -> None:
    """Write each pasted link's outcome back to Supabase (the dashboard shows it) and into SUMMARY.md."""
    log = _load(MANUAL_LOG) if MANUAL_LOG.exists() else []
    lines = ["", "## Manual links", "", "| Outcome | Link | Job | Note |", "|---|---|---|---|"]
    for e in log:
        if e["status"] == "pending":
            ok = e["job_id"] in built
            e.update(status="done" if ok else "failed", note=e["note"] if ok else "scored but no resume was built")
        lines.append(f"| {e['status']} | {e['url']} | {e.get('job_id') or ''} | {e['note']} |")
        try:
            store.update_manual_link(e["link_id"], status=e["status"], job_id=e.get("job_id"), run_id=run_id,
                                     note=e["note"][:500])
        except Exception as ex:
            print(f"manual link {e['link_id']} not updated: {ex}", file=sys.stderr)
    _dump(MANUAL_LOG, log)
    with open(summary, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"manual links: {sum(e['status'] == 'done' for e in log)} done, "
          f"{sum(e['status'] == 'duplicate' for e in log)} duplicate, {sum(e['status'] == 'failed' for e in log)} failed")


NET_HOSTS = {
    "linkedin": "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=engineer&location=California&start=0",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs",
    "lever": "https://api.lever.co/v0/postings/leverdemo?mode=json&limit=1",   # Lever's public demo board
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/supabase",
    "hn_algolia": "https://hn.algolia.com/api/v1/search?query=hiring&hitsPerPage=1",
    "ycombinator": "https://www.ycombinator.com/jobs",
    "tectonic_bundle": "https://relay.fullyjustified.net/default_bundle_v33.tar",
    "google_sheets": "https://sheets.googleapis.com/$discovery/rest?version=v4",
    "google_oauth": "https://oauth2.googleapis.com/tokeninfo",
}
REACHABLE_ONLY = {"google_oauth"}   # answers 400 without a token; any reply other than a 403 means the host is allowed


def cmd_netcheck(a) -> None:
    """Probe every outbound host the pipeline needs; prints one line per host. Exit 0 always."""
    from .sources.http import session
    s = session()
    for name, url in NET_HOSTS.items():
        try:
            r = s.head(url, timeout=20, allow_redirects=False) if name == "tectonic_bundle" else s.get(url, timeout=20)
            deny = r.headers.get("x-deny-reason", "")
            ok = (r.status_code < 400 or (name in REACHABLE_ONLY and r.status_code != 403)) and not deny
            print(f"{'OK  ' if ok else 'FAIL'} {name:16} {r.status_code} {deny}")
        except Exception as e:
            print(f"FAIL {name:16} {type(e).__name__}: {str(e)[:80]}")
    from .build import tectonic_path
    print(f"{'OK  ' if tectonic_path() else 'FAIL'} tectonic_binary  {tectonic_path() or 'not installed'}")


def cmd_sync_storage(a) -> None:
    """Upload every resume/cover-letter PDF under out/ that is missing from the Storage bucket (idempotent)."""
    from .store import get_store
    store = get_store()
    if not hasattr(store, "upload"):
        print("no SUPABASE_URL/SUPABASE_SERVICE_KEY; nothing to sync")
        return
    files = sorted(p for p in OUT.rglob("*.pdf"))
    by_dir: dict[Path, list[Path]] = {}
    for f in files:
        by_dir.setdefault(f.parent, []).append(f)
    up = 0
    for d, fs in by_dir.items():
        prefix = str(d.relative_to(config.ROOT))
        have = store.list_keys(prefix)
        for f in fs:
            key = str(f.relative_to(config.ROOT))
            if key not in have:
                store.upload(f, key); up += 1
    print(f"storage sync: {len(files)} PDFs under out/, uploaded {up} missing")


def cmd_sheet_sync(a) -> None:
    """Copy applications into the user's Google Sheet (pipeline/sheets.py). Never fails the run: problems print as
    a `sheet: FAILED` line for the report."""
    import os
    from . import sheets
    from .store import get_store
    if not os.environ.get("GOOGLE_SA_JSON"):
        print("no GOOGLE_SA_JSON; skipping sheet sync")
        return
    store = get_store()
    if not hasattr(store, "applied_jobs"):
        print("no SUPABASE_URL/SUPABASE_SERVICE_KEY; skipping sheet sync (applications live in Supabase)")
        return
    cfg = load_prefs().get("sheet") or {}
    sheet_id = os.environ.get("GOOGLE_SHEET_ID") or cfg.get("id")
    if not sheet_id:
        print("no GOOGLE_SHEET_ID; skipping sheet sync")
        return
    try:
        client = sheets.SheetsClient(sheet_id, sheets.load_credentials())
        c = sheets.sync(store, client, cfg.get("tab", "Applications"), dry_run=a.dry_run)
    except Exception as e:
        print(f"sheet: FAILED {type(e).__name__}: {str(e)[:300]}")
        return
    print(f"sheet{' (dry run, nothing written)' if a.dry_run else ''}: {c['added']} added, {c['updated']} updated, "
          f"{c['linked']} linked, {c['unchanged']} unchanged")


def cmd_discover(a) -> None:
    from .sources.ats_boards import discover
    for slug in a.slugs:
        print(slug, discover(slug))


def cmd_all(a) -> None:
    cmd_start(a)
    if runctx.settings()["mode"] == runctx.MANUAL:
        cmd_manual(a)
    elif runctx.settings()["mode"] != "backlog":
        cmd_fetch(a)
        cmd_dedupe(a)
        cmd_prefilter(a)
    if runctx.settings()["mode"] != runctx.MANUAL:
        cmd_backlog(a)
    if a.heuristic:
        cmd_heuristic(a)
        cmd_build(a)
        if not a.dry_run:
            cmd_publish(a)
    else:
        print("Now write work/decisions.json (see CLAUDE.md), then run: build, publish")


def main(argv=None) -> None:
    ensure_dirs()
    p = argparse.ArgumentParser(prog="pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)

    def run_flags(sp):
        sp.add_argument("--max", type=int); sp.add_argument("--min", type=int)
        sp.add_argument("--mode", choices=runctx.MODES); sp.add_argument("--loc")
        sp.add_argument("--lookback-hours", dest="lookback_hours", type=int)
        sp.add_argument("--manual", help="manual sprint: request_id of the links pasted in the dashboard")
    run_flags(sub.add_parser("start"))
    sub.add_parser("backlog")
    sub.add_parser("manual")
    sub.add_parser("select")
    f = sub.add_parser("fetch"); f.add_argument("--sources", default="")
    sub.add_parser("dedupe")
    sub.add_parser("prefilter")
    sub.add_parser("library")
    sub.add_parser("heuristic")
    sub.add_parser("build")
    sub.add_parser("publish")
    d = sub.add_parser("discover"); d.add_argument("slugs", nargs="+")
    sub.add_parser("netcheck")
    sub.add_parser("sync-storage")
    ss = sub.add_parser("sheet-sync"); ss.add_argument("--dry-run", action="store_true")
    al = sub.add_parser("all"); al.add_argument("--sources", default=""); al.add_argument("--heuristic", action="store_true")
    run_flags(al)
    al.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    {"start": cmd_start, "backlog": cmd_backlog, "manual": cmd_manual, "select": cmd_select, "fetch": cmd_fetch, "dedupe": cmd_dedupe, "prefilter": cmd_prefilter, "library": cmd_library,
     "heuristic": cmd_heuristic, "build": cmd_build, "publish": cmd_publish, "discover": cmd_discover,
     "netcheck": cmd_netcheck, "sync-storage": cmd_sync_storage, "sheet-sync": cmd_sheet_sync,
     "all": cmd_all}[a.cmd](a)


if __name__ == "__main__":
    main()
