"""Public JSON boards: Greenhouse, Lever, Ashby. The most reliable source; needs a company slug list."""
from __future__ import annotations

import html
from datetime import datetime, timezone

from bs4 import BeautifulSoup
from dateutil import parser as dtparse

from ..models import JobCandidate
from .http import get, session
from .pay import parse_salary

GH = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
LEVER = "https://api.lever.co/v0/postings/{slug}?mode=json"
ASHBY = "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"


def _html_to_text(h: str) -> str:
    if not h:
        return ""
    h = html.unescape(h)
    return BeautifulSoup(h, "html.parser").get_text("\n", strip=True)


def _iso(ts) -> str | None:
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts / 1000 if ts > 1e11 else ts, tz=timezone.utc).isoformat()
    try:
        d = dtparse.parse(str(ts))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def _recent(iso: str | None, since: datetime) -> bool:
    if not iso:
        return True            # unknown date: let dedupe decide
    return dtparse.parse(iso) >= since


def gh_job(name: str, j: dict) -> JobCandidate:
    loc = (j.get("location") or {}).get("name", "")
    return JobCandidate(
        source="greenhouse", source_id=str(j["id"]), company=name, title=j.get("title", ""),
        location=loc, url=j.get("absolute_url", ""), apply_url=j.get("absolute_url", ""),
        posted_at=_iso(j.get("first_published") or j.get("updated_at")), remote="remote" in loc.lower(),
        jd_text=_html_to_text(j.get("content", "")),
        extra={"departments": [d.get("name") for d in j.get("departments", [])]})


def greenhouse(name: str, slug: str, since: datetime, s) -> list[JobCandidate]:
    r = get(s, GH.format(slug=slug))
    if r is None or r.status_code != 200:
        raise RuntimeError(f"greenhouse {slug}: {'no response' if r is None else r.status_code}")
    return [c for c in (gh_job(name, j) for j in r.json().get("jobs", [])) if _recent(c.posted_at, since)]


def lever_job(name: str, j: dict) -> JobCandidate:
    cats = j.get("categories") or {}
    loc = cats.get("location", "") or ", ".join(j.get("allLocations") or [])
    text = j.get("descriptionPlain", "") + "\n" + "\n".join(
        (l.get("text", "") and f"{l['text']}\n{_html_to_text(l.get('content',''))}") for l in j.get("lists", []))
    return JobCandidate(
        source="lever", source_id=j["id"], company=name, title=j.get("text", ""), location=loc,
        url=j.get("hostedUrl", ""), apply_url=j.get("applyUrl") or j.get("hostedUrl", ""),
        posted_at=_iso(j.get("createdAt")),
        remote="remote" in (loc + " " + (j.get("workplaceType") or "")).lower(), jd_text=text,
        extra={"team": cats.get("team"), "commitment": cats.get("commitment")})


def lever(name: str, slug: str, since: datetime, s) -> list[JobCandidate]:
    r = get(s, LEVER.format(slug=slug))
    if r is None or r.status_code != 200:
        raise RuntimeError(f"lever {slug}: {'no response' if r is None else r.status_code}")
    return [c for c in (lever_job(name, j) for j in r.json()) if _recent(c.posted_at, since)]


def _ashby_salary(comp: dict, summ: str) -> tuple[int | None, int | None]:
    """Prefer Ashby's structured yearly USD salary; fall back to the summary text ("$180K – $233K")."""
    for c in comp.get("summaryComponents") or []:
        if (c.get("compensationType") == "Salary" and c.get("interval") == "1 YEAR"
                and c.get("currencyCode", "USD") == "USD" and c.get("minValue")):
            return int(c["minValue"]), (int(c["maxValue"]) if c.get("maxValue") else None)
    return parse_salary(summ)


def ashby_job(name: str, j: dict) -> JobCandidate:
    loc = j.get("location", "") or ""
    comp = (j.get("compensation") or {})
    summ = comp.get("compensationTierSummary") or ""
    smin, smax = _ashby_salary(comp, summ)
    return JobCandidate(
        source="ashby", source_id=j["id"], company=name, title=j.get("title", ""), location=loc,
        url=j.get("jobUrl", ""), apply_url=j.get("applyUrl") or j.get("jobUrl", ""), posted_at=_iso(j.get("publishedAt")),
        remote=bool(j.get("isRemote")) or "remote" in loc.lower(), salary_min=smin, salary_max=smax,
        jd_text=j.get("descriptionPlain") or _html_to_text(j.get("descriptionHtml", "")),
        extra={"department": j.get("department"), "team": j.get("team"), "employment": j.get("employmentType"),
               "comp": summ})


def ashby(name: str, slug: str, since: datetime, s) -> list[JobCandidate]:
    r = get(s, ASHBY.format(slug=slug))
    if r is None or r.status_code != 200:
        raise RuntimeError(f"ashby {slug}: {'no response' if r is None else r.status_code}")
    return [c for c in (ashby_job(name, j) for j in r.json().get("jobs", [])) if _recent(c.posted_at, since)]


FETCHERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}


def fetch(prefs: dict, since: datetime, stats: dict) -> list[JobCandidate]:
    s = session()
    s.headers["Accept"] = "application/json"
    out: list[JobCandidate] = []
    per: dict[str, int] = {}
    for w in prefs.get("ats_watchlist") or []:
        fn = FETCHERS.get(w.get("ats"))
        if not fn:
            continue
        try:
            rows = fn(w["name"], w["slug"], since, s)
            per[w["name"]] = len(rows)
            out.extend(rows)
        except Exception as e:
            stats.setdefault("errors", []).append(str(e))
    stats["ats_per_company"] = per
    stats["ats_total"] = len(out)
    return out


def discover(slug: str) -> dict[str, str]:
    """Which ATS answers for this slug? Used by `run.py discover`."""
    s = session()
    res = {}
    for ats, url in (("greenhouse", GH), ("lever", LEVER), ("ashby", ASHBY)):
        r = get(s, url.format(slug=slug), retries=0)
        if r is not None and r.status_code == 200:
            try:
                data = r.json()
                n = len(data.get("jobs", data) if isinstance(data, dict) else data)
                res[ats] = f"ok ({n} jobs)"
            except Exception:
                res[ats] = "200 but not JSON"
        else:
            res[ats] = "no response" if r is None else str(r.status_code)
    return res
