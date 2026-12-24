from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILE = Path(os.environ["PROFILE_DIR"]) if os.environ.get("PROFILE_DIR") else ROOT / "profile"
WORK = ROOT / "work"
OUT = ROOT / "out"
STATE = Path(os.environ["STATE_DIR"]) if os.environ.get("STATE_DIR") else ROOT / "state"
MASTER_TEX = PROFILE / "master_resume.tex"
TZ = ZoneInfo("America/Los_Angeles")


def load_prefs() -> dict:
    with open(PROFILE / "preferences.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def now_local() -> datetime:
    return datetime.now(TZ)


def run_date() -> str:
    return os.environ.get("RUN_DATE") or now_local().strftime("%Y-%m-%d")


def since_utc(prefs: dict | None = None) -> datetime:
    prefs = prefs or load_prefs()
    hours = os.environ.get("LOOKBACK_HOURS")
    if not hours:
        try:
            from .runctx import RUN_FILE
            import json
            hours = json.loads(RUN_FILE.read_text())["settings"]["lookback_hours"] if RUN_FILE.exists() else None
        except Exception:
            hours = None
    hours = int(hours or prefs.get("lookback_hours", 26))
    return datetime.now(timezone.utc) - timedelta(hours=hours)


def ensure_dirs() -> None:
    for d in (WORK, OUT, STATE):
        d.mkdir(parents=True, exist_ok=True)
