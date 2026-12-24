"""LinkedIn public (guest) job search. No login, no cookies. Rate-limited after a handful of searches."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from ..models import JobCandidate
from .http import get, jitter, session
from .pay import parse_salary

SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{id}"


def _text(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""


def search(keywords: str, location: str, *, since_seconds: int, exp_levels: list[str] | None, pages: int = 4,
           s=None, stats: dict | None = None, remote_only: bool = False) -> list[dict]:
    s = s or session()
    out: list[dict] = []
    start = 0
    for page in range(pages):
        params = {"keywords": keywords, "location": location, "f_TPR": f"r{since_seconds}",
                  "start": start, "sortBy": "DD"}
        if exp_levels:
            params["f_E"] = ",".join(exp_levels)
        if remote_only:
            params["f_WT"] = "2"
        r = get(s, SEARCH, params=params)
        if r is None or r.status_code != 200 or not r.text.strip():
            if stats is not None:
                stats.setdefault("errors", []).append(f"linkedin search '{keywords}' p{page}: "
                                                      f"{'no response' if r is None else r.status_code}")
            break
        soup = BeautifulSoup(r.text, "html.parser")
        cards = soup.select("div.base-card, li > div[data-entity-urn]")
        if not cards:
            break
        for c in cards:
            urn = c.get("data-entity-urn") or ""
            m = re.search(r"(\d+)$", urn)
            link = c.select_one("a.base-card__full-link")
            jid = m.group(1) if m else (re.search(r"-(\d+)\?", link["href"]).group(1) if link else "")
            if not jid:
                continue
            t = c.select_one("time")
            out.append({
                "id": jid,
                "title": _text(c.select_one("h3.base-search-card__title")),
                "company": _text(c.select_one("h4.base-search-card__subtitle")),
                "location": _text(c.select_one("span.job-search-card__location")),
                "posted_at": (t.get("datetime") if t else None),
                "url": f"https://www.linkedin.com/jobs/view/{jid}/",
            })
        start += len(cards)          # LinkedIn returns 10 or 25 cards per page depending on mood
        if len(cards) < 10:
            break
        jitter()
    return out


def detail(jid: str, s=None) -> dict:
    s = s or session()
    r = get(s, DETAIL.format(id=jid))
    if r is None or r.status_code != 200:
        return {"error": "no response" if r is None else r.status_code}
    soup = BeautifulSoup(r.text, "html.parser")
    desc = soup.select_one("div.show-more-less-html__markup")
    crit = {}
    for li in soup.select("li.description__job-criteria-item"):
        h = _text(li.select_one("h3"))
        v = _text(li.select_one("span"))
        if h:
            crit[h] = v
    apply_url = ""
    code = soup.select_one("code#applyUrl")
    if code:
        m = re.search(r'https?://[^"\s<>]+', code.get_text())
        if m:
            apply_url = m.group(0).replace("&amp;", "&")
    sal = soup.select_one("div.salary, div.compensation__salary")
    loc = soup.select_one("span.topcard__flavor--bullet")
    return {
        # top card: search cards carry these too, but a single pasted link only has this page
        "title": _text(soup.select_one("h2.top-card-layout__title, h1.top-card-layout__title")),
        "company": _text(soup.select_one("a.topcard__org-name-link, span.topcard__flavor a, .topcard__flavor-row span.topcard__flavor")),
        "location": _text(loc),
        "jd_text": desc.get_text("\n", strip=True) if desc else "",
        "applicants": _text(soup.select_one("span.num-applicants__caption, figcaption.num-applicants__caption")),
        "criteria": crit,
        "apply_url": apply_url,
        "salary_text": _text(sal),
        "posted_text": _text(soup.select_one("span.posted-time-ago__text")),
    }


def fetch(prefs: dict, since: datetime, stats: dict, max_details: int = 80) -> list[JobCandidate]:
    cfg = prefs.get("linkedin") or {}
    searches = cfg.get("searches") or []
    from ..prefilter import run_locations
    locs = run_locations()
    if locs:   # sprint with specific places: same keywords, those places; cap total searches for rate limits
        kws = list(dict.fromkeys(q["keywords"] for q in searches))
        per = max(1, 8 // len(locs))
        searches = [{"keywords": k, "location": l} for l in locs for k in kws[:per]][:8]
    exp = [str(x) for x in (cfg.get("experience_levels") or [])]
    since_seconds = max(3600, int((datetime.now(timezone.utc) - since).total_seconds()))
    s = session()
    seen: dict[str, dict] = {}
    for q in searches:
        is_remote = q["location"].strip().lower() == "remote"
        rows = search(q["keywords"], "United States" if is_remote else q["location"].title(),
                      since_seconds=since_seconds, exp_levels=exp, s=s, stats=stats, remote_only=is_remote)
        stats.setdefault("linkedin_searches", []).append({"q": q, "n": len(rows)})
        for r in rows:
            seen.setdefault(r["id"], r)
        if not rows:   # rate limited or empty; don't hammer
            jitter(3, 6)
        else:
            jitter()
    # Spend the detail-request budget only on cards that can pass the hard rules.
    from ..prefilter import _location_ok, _title_ok
    kept = {}
    for jid, r in seen.items():
        stub = JobCandidate(source="linkedin", source_id=jid, company=r["company"], title=r["title"],
                            location=r["location"], remote="remote" in r["location"].lower())
        if _title_ok(r["title"], prefs)[0] and _location_ok(stub, prefs)[0]:
            kept[jid] = r
    stats["linkedin_cards"] = len(seen)
    stats["linkedin_cards_after_title_location"] = len(kept)
    seen = kept
    out: list[JobCandidate] = []
    for i, (jid, r) in enumerate(seen.items()):
        if i >= max_details:
            stats.setdefault("errors", []).append(f"linkedin: detail cap {max_details} reached, {len(seen)-i} skipped")
            break
        d = detail(jid, s)
        jitter(1.2, 2.5)
        if "error" in d:
            stats.setdefault("errors", []).append(f"linkedin detail {jid}: {d['error']}")
            d = {}
        smin, smax = parse_salary(d.get("salary_text", ""))
        loc = r["location"]
        out.append(JobCandidate(
            source="linkedin", source_id=jid, company=r["company"], title=r["title"], location=loc,
            url=r["url"], apply_url=d.get("apply_url") or r["url"], posted_at=r.get("posted_at"),
            remote="remote" in (loc + " " + d.get("jd_text", "")[:300]).lower(),
            salary_min=smin, salary_max=smax, applicants=d.get("applicants", ""),
            criteria=d.get("criteria", {}), jd_text=d.get("jd_text", ""),
            extra={"salary_text": d.get("salary_text", "")},
        ))
    stats["linkedin_total"] = len(out)
    return out
