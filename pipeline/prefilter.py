"""Hard rules from preferences.yaml plus a cheap keyword prescore used to rank candidates for Claude."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from .models import JobCandidate

YEARS_RE = re.compile(r"(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b[^.\n]{0,60}?"
                      r"(?:experience|exp\b|industry|professional|working)", re.I)
YEARS_RE2 = re.compile(r"(?:experience|minimum|at least)[^.\n]{0,40}?(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)

PROFILE_KEYWORDS = {
    # weight: keywords (matched case-insensitively on title + JD). Tuned to the sample profile in profile/;
    # change them to the skills on your own master resume.
    3: ["claude", "llm", "anthropic", "rag", "agentic", "agents", "vector", "embeddings", "evals", "evaluation",
        "typescript", "python", "new grad", "entry level", "early career", "0-2 years", "1+ year", "1-2 years"],
    2: ["docker", "aws", "postgres", "sql", "api", "fastapi", "flask", "react", "next.js", "full stack",
        "full-stack", "fullstack", "backend", "frontend", "prompt", "redis", "dbt", "data pipeline", "testing",
        "playwright", "scikit", "pandas", "dashboard", "logistics", "startup", "founding"],
    1: ["javascript", "html", "css", "java", "statistics", "machine learning", "data science", "analytics",
        "github actions", "ci/cd", "lightgbm", "metabase", "stripe", "healthcare", "on-call"],
}


@dataclass
class Verdict:
    keep: bool
    reason: str = ""
    prescore: int = 0
    years_required: int | None = None


def years_required(jd: str) -> int | None:
    vals = []
    for m in YEARS_RE.finditer(jd):
        vals.append(int(m.group(1)))
    for m in YEARS_RE2.finditer(jd):
        vals.append(int(m.group(1)))
    vals = [v for v in vals if 0 <= v <= 20]
    return min(vals) if vals else None


def prescore(c: JobCandidate) -> int:
    text = (c.title + "\n" + c.jd_text).lower()
    score = 0
    for w, kws in PROFILE_KEYWORDS.items():
        for kw in kws:
            if kw in text:
                score += w
    return min(100, score * 2)


def _title_ok(title: str, prefs: dict) -> tuple[bool, str]:
    t = " " + re.sub(r"[^a-z0-9+#. ]+", " ", title.lower()) + " "
    for x in prefs["titles"]["exclude"]:
        x = x.lower()
        if re.search(r"(?<![a-z0-9])" + re.escape(x.strip()) + r"(?![a-z0-9])", t):
            return False, f"title excludes '{x.strip()}'"
    if not any(inc.lower() in t for inc in prefs["titles"]["include"]):
        return False, "title not in include list"
    return True, ""


def run_locations() -> list[str] | None:
    """Per-run override from RUN_LOCATIONS: None = not set, [] = any location, else a list of places."""
    from .runctx import RUN_FILE, parse_locations
    raw = os.environ.get("RUN_LOCATIONS", "").strip()
    if raw:
        loc = parse_locations(raw)
    elif RUN_FILE.exists():
        import json
        loc = json.loads(RUN_FILE.read_text()).get("settings", {}).get("loc")
    else:
        loc = None
    if loc is None:
        return None
    return [] if loc == "any" else list(loc)


def _location_ok(c: JobCandidate, prefs: dict) -> tuple[bool, str]:
    loc = (c.location or "").lower()
    override = run_locations()
    if override == [] or (override is None and prefs["locations"].get("mode", "any") == "any"):
        return True, ""                          # no location limit
    if c.remote and prefs["locations"].get("remote_ok", True):
        return True, ""
    if not loc:
        return True, ""
    if override:                                 # sprint list: plain substring match, e.g. "new york", "united states"
        if any(a in loc for a in override if a != "remote"):
            return True, ""
        return False, f"location '{c.location}' not in this run's list"
    generic_terms = {"united states", "usa", "us", "remote", "california", "ca"}
    specific = [a for a in prefs["locations"]["allow"] if a not in generic_terms and a != "sf"]
    if any(a in loc for a in specific) or re.search(r"(?<![a-z])sf(?![a-z])", loc):
        return True, ""
    # Generic matches ("United States", "California") count only when no other city is named,
    # so "New York, United States" is dropped but "United States" or "Remote (US)" is kept.
    first = re.split(r"[,/(|]", loc)[0].strip()
    if any(a in loc for a in prefs["locations"]["allow"]) and (not first or first in generic_terms
                                                              or "remote" in first):
        return True, ""
    # vague location field ("In-Office", "Headquarters"): look for an allowed city in the posting itself
    generic = {"united states", "remote", "california", "sf"}
    head = (c.jd_text or "")[:3000].lower()
    if any(a in head for a in prefs["locations"]["allow"] if a not in generic):
        return True, ""
    if "remote" in head and prefs["locations"].get("remote_ok", True) and not re.search(r"[a-z]+, [a-z]{2}\b", loc):
        return True, ""
    return False, f"location '{c.location}' not allowed"


def judge(c: JobCandidate, prefs: dict) -> Verdict:
    ok, why = _title_ok(c.title, prefs)
    if not ok:
        return Verdict(False, why)
    if c.company.strip().lower() in {x.lower() for x in prefs["companies"].get("exclude", [])}:
        return Verdict(False, "company excluded")
    ok, why = _location_ok(c, prefs)
    if not ok:
        return Verdict(False, why)
    yrs = years_required(c.jd_text) if c.jd_text else None
    maxy = int(prefs.get("max_years_required", 2))
    junior_title = re.search(r"new grad|entry|early career|associate|junior|university", c.title, re.I)
    if yrs is not None and yrs > maxy and not junior_title:
        return Verdict(False, f"requires {yrs}+ years", years_required=yrs)
    return Verdict(True, "", prescore(c), yrs)
