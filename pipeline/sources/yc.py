"""Y Combinator public jobs listing (ycombinator.com/jobs). Best effort; posting dates are not exposed."""
from __future__ import annotations

import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..models import JobCandidate
from .http import get, jitter, session

LIST_URLS = [
    "https://www.ycombinator.com/jobs/role/software-engineer",
    "https://www.ycombinator.com/jobs/role/data-scientist",
    "https://www.ycombinator.com/jobs",
]
JOB_RE = re.compile(r"^/companies/([^/]+)/jobs/([A-Za-z0-9]+)-([^/?#]+)$")


def fetch(prefs: dict, since: datetime, stats: dict, max_jobs: int = 40) -> list[JobCandidate]:
    s = session()
    links: dict[str, tuple[str, str, str]] = {}
    for u in LIST_URLS:
        r = get(s, u, retries=0)
        if r is None or r.status_code != 200:
            stats.setdefault("errors", []).append(f"yc list {u}: {'no response' if r is None else r.status_code}")
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.select("a[href]"):
            m = JOB_RE.match(a["href"])
            if m:
                links.setdefault(m.group(2), (m.group(1), m.group(3).replace("-", " "), a.get_text(" ", strip=True)))
        jitter(0.8, 1.5)
    out = []
    for i, (jid, (company_slug, title_slug, anchor)) in enumerate(links.items()):
        if i >= max_jobs:
            break
        url = f"https://www.ycombinator.com/companies/{company_slug}/jobs/{jid}-{title_slug.replace(' ', '-')}"
        r = get(s, url, retries=0)
        jitter(0.6, 1.2)
        if r is None or r.status_code != 200:
            continue
        out.append(job_from_page(url, jid, company_slug, anchor or title_slug.title(), r.text))
    stats["yc_total"] = len(out)
    return out


def job_from_page(url: str, jid: str, company_slug: str, fallback_title: str, page: str) -> JobCandidate:
    soup = BeautifulSoup(page, "html.parser")
    h1 = soup.select_one("h1")
    title = h1.get_text(" ", strip=True) if h1 else fallback_title
    text = soup.get_text("\n", strip=True)
    loc_m = re.search(r"(Remote[^\n]{0,40}|San Francisco[^\n]{0,30}|(?:[A-Z][a-z]+ ){0,2}[A-Z][a-z]+, [A-Z]{2}\b[^\n]{0,20})", text)
    company = company_slug.replace("-", " ").title()
    ct = soup.select_one("title")
    if ct and " at " in ct.get_text():
        company = ct.get_text().split(" at ", 1)[1].split("|")[0].strip()
    return JobCandidate(
        source="yc", source_id=jid, company=company, title=title[:120], location=(loc_m.group(0) if loc_m else ""),
        url=url, apply_url=url, posted_at=None, remote="remote" in text[:3000].lower(), jd_text=text[:12000])
