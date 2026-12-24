"""Adzuna aggregator (covers much of what Indeed/Glassdoor list). Needs ADZUNA_APP_ID / ADZUNA_APP_KEY."""
from __future__ import annotations

import os
from datetime import datetime

from ..models import JobCandidate
from .http import get, session

URL = "https://api.adzuna.com/v1/api/jobs/us/search/{page}"


def fetch(prefs: dict, since: datetime, stats: dict) -> list[JobCandidate]:
    app_id, key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and key):
        stats.setdefault("errors", []).append("adzuna: credentials not set, skipped")
        return []
    s = session()
    out = []
    for q in (prefs.get("linkedin") or {}).get("searches") or []:
        r = get(s, URL.format(page=1), params={"app_id": app_id, "app_key": key, "what": q["keywords"],
                                                "where": q["location"], "max_days_old": 1, "results_per_page": 50,
                                                "content-type": "application/json"})
        if r is None or r.status_code != 200:
            stats.setdefault("errors", []).append(f"adzuna '{q['keywords']}': {'no response' if r is None else r.status_code}")
            continue
        for j in r.json().get("results", []):
            out.append(JobCandidate(
                source="adzuna", source_id=str(j["id"]), company=(j.get("company") or {}).get("display_name", ""),
                title=j.get("title", ""), location=(j.get("location") or {}).get("display_name", ""),
                url=j.get("redirect_url", ""), apply_url=j.get("redirect_url", ""), posted_at=j.get("created"),
                salary_min=int(j["salary_min"]) if j.get("salary_min") else None,
                salary_max=int(j["salary_max"]) if j.get("salary_max") else None,
                jd_text=j.get("description", "")))
    stats["adzuna_total"] = len(out)
    return out
