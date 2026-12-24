"""Hacker News monthly 'Ask HN: Who is hiring?' thread via the Algolia API."""
from __future__ import annotations

import html
import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..models import JobCandidate
from .http import get, session

ALGOLIA = "https://hn.algolia.com/api/v1"


def fetch(prefs: dict, since: datetime, stats: dict) -> list[JobCandidate]:
    s = session()
    r = get(s, f"{ALGOLIA}/search_by_date", params={"query": "Ask HN: Who is hiring?", "tags": "story,author_whoishiring",
                                                     "hitsPerPage": 3})
    if r is None or r.status_code != 200:
        stats.setdefault("errors", []).append("hn: story search failed")
        return []
    hits = [h for h in r.json().get("hits", []) if h.get("title", "").lower().startswith("ask hn: who is hiring")]
    if not hits:
        stats.setdefault("errors", []).append("hn: no who-is-hiring thread found")
        return []
    story = hits[0]
    r = get(s, f"{ALGOLIA}/search_by_date", params={"tags": f"comment,story_{story['objectID']}", "hitsPerPage": 300,
                                                     "numericFilters": f"created_at_i>{int(since.timestamp())}"})
    if r is None or r.status_code != 200:
        stats.setdefault("errors", []).append("hn: comment search failed")
        return []
    out = []
    for c in r.json().get("hits", []):
        if c.get("parent_id") != int(story["objectID"]):
            continue                      # replies, not postings
        text = BeautifulSoup(html.unescape(c.get("comment_text") or ""), "html.parser").get_text("\n", strip=True)
        if not text:
            continue
        first = text.split("\n", 1)[0]
        parts = [p.strip() for p in re.split(r"\s\|\s|\|", first) if p.strip()]
        company = parts[0] if parts else "Unknown"
        role = next((p for p in parts[1:] if re.search(r"engineer|developer|scientist|analyst|ml|ai", p, re.I)), "")
        loc = next((p for p in parts[1:] if re.search(r"remote|san francisco|sf|bay area|new york|ca\b|,", p, re.I)), "")
        if not role:
            continue
        out.append(JobCandidate(
            source="hn", source_id=str(c["objectID"]), company=company[:80], title=role[:120], location=loc[:80],
            url=f"https://news.ycombinator.com/item?id={c['objectID']}",
            apply_url=(re.search(r"https?://\S+", text).group(0).rstrip(").,") if re.search(r"https?://\S+", text) else ""),
            posted_at=datetime.utcfromtimestamp(c["created_at_i"]).isoformat() + "+00:00",
            remote="remote" in first.lower(), jd_text=text, extra={"thread": story.get("title")}))
    stats["hn_total"] = len(out)
    return out
