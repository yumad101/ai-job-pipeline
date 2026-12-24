"""Per-run context: settings (max/min/mode/locations/lookback) and the run's own output folder.

`pipeline.run start` writes work/run.json; every later step reads it. Settings arrive from the routine's
per-run text (a sprint) or fall back to preferences.yaml (the morning run). All values are clamped here,
so a typo or an oversized request can never push a run past the hard caps.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from .config import OUT, ROOT, WORK, load_prefs, now_local

RUN_FILE = WORK / "run.json"
HARD_MAX = 25            # resumes per run
FIT_FLOOR = 40           # never tailor below this fit, even to reach `min`
MODES = ("fresh", "backlog", "both")
MANUAL = "manual"        # mode of a manual sprint: links the user pasted into the dashboard


def _clamp(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def parse_locations(raw) -> list[str] | str | None:
    """None = use preferences; "any" = no limit; else up to 5 lower-cased places."""
    if raw is None:
        return None
    if isinstance(raw, list):
        items = raw
    else:
        raw = str(raw).strip()
        if not raw:
            return None
        if raw.lower() in ("any", "anywhere", "all"):
            return "any"
        items = raw.split(",")
    places = [str(x).strip().strip('"\'').lower() for x in items if str(x).strip().strip('"\'')]
    return places[:5] or None


def make_settings(prefs: dict, max_=None, min_=None, mode=None, loc=None, lookback=None, manual=None) -> dict:
    if manual:   # every pasted link is tailored; `manual` sets max to the link count once it has read them
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", str(manual)):
            raise ValueError(f"--manual must be the request UUID the dashboard sent, got {manual!r}")
        return {"max": HARD_MAX, "min": 0, "mode": MANUAL, "manual": str(manual), "loc": None,
                "lookback_hours": int(prefs.get("lookback_hours", 26)), "fit_floor": 0}
    mx = _clamp(max_, 1, HARD_MAX, min(HARD_MAX, int(prefs.get("daily_cap", 10))))
    mn = _clamp(min_, 0, mx, 0)
    md = mode if mode in MODES else ("both" if mn > 0 else "fresh")
    lb = _clamp(lookback, 6, 168, int(prefs.get("lookback_hours", 26)))
    return {"max": mx, "min": mn, "mode": md, "loc": parse_locations(loc), "lookback_hours": lb,
            "fit_floor": FIT_FLOOR}


def start(prefs: dict | None = None, **kw) -> dict:
    prefs = prefs or load_prefs()
    WORK.mkdir(parents=True, exist_ok=True)
    for f in WORK.glob("*.json"):           # stale files from an earlier run must not leak into this one
        f.unlink()
    now = now_local()
    date = os.environ.get("RUN_DATE") or now.strftime("%Y-%m-%d")
    hhmm = now.strftime("%H%M")
    outdir = OUT / date / hhmm
    n = 2
    while outdir.exists():
        outdir = OUT / date / f"{hhmm}-{n}"
        n += 1
    ctx = {"run_id": f"{date}-{outdir.name}", "date": date, "outdir": str(outdir.relative_to(ROOT)),
           "started_at": datetime.now(timezone.utc).isoformat(), "settings": make_settings(prefs, **kw)}
    RUN_FILE.write_text(json.dumps(ctx, indent=1), encoding="utf-8")
    return ctx


def current() -> dict:
    if RUN_FILE.exists():
        return json.loads(RUN_FILE.read_text(encoding="utf-8"))
    return start()


def outdir() -> Path:
    p = ROOT / current()["outdir"]
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings() -> dict:
    return current()["settings"]


def update_settings(**kw) -> dict:
    ctx = current()
    ctx["settings"].update(kw)
    RUN_FILE.write_text(json.dumps(ctx, indent=1), encoding="utf-8")
    return ctx["settings"]


def select(fresh_scores: dict[str, int], backlog_scores: dict[str, int], s: dict) -> tuple[list[str], dict]:
    """Which candidate ids to tailor. fresh_scores/backlog_scores map id → fit_score.

    fresh mode:   best fresh jobs (fit >= floor), up to max.
    backlog mode: best backlog jobs (fit >= floor), up to max.
    both mode:    best fresh jobs up to max; if that is fewer than `min`, top up from the backlog to `min`.
    manual mode:  every candidate, whatever its fit (the user picked them), up to max.
    """
    if s["mode"] == MANUAL:
        picked = [i for i, _ in sorted({**fresh_scores, **backlog_scores}.items(), key=lambda x: -(x[1] or 0))][: s["max"]]
        return picked, {"picked": len(picked), "from_fresh": len(picked), "from_backlog": 0, "shortfall": 0}
    floor = s.get("fit_floor", FIT_FLOOR)
    fresh = [i for i, f in sorted(fresh_scores.items(), key=lambda x: -(x[1] or 0)) if (f or 0) >= floor]
    back = [i for i, f in sorted(backlog_scores.items(), key=lambda x: -(x[1] or 0)) if (f or 0) >= floor]
    if s["mode"] == "backlog":
        picked = back[: s["max"]]
    else:
        picked = fresh[: s["max"]]
        if s["mode"] == "both" and len(picked) < s["min"]:
            picked += [i for i in back if i not in picked][: s["min"] - len(picked)]
    info = {"picked": len(picked), "from_fresh": len([i for i in picked if i in fresh_scores]),
            "from_backlog": len([i for i in picked if i in backlog_scores]),
            "shortfall": max(0, s["min"] - len(picked))}
    return picked, info
