"""Manual sprint: one job per link the user pasted into the dashboard.

Links on sites the cloud routine can read (LinkedIn guest pages, Greenhouse/Lever/Ashby APIs, YC) are fetched;
anything else (Indeed, Glassdoor, Workday, company sites) uses the description the user pasted with the link.
`normalize_url` and `classify` must stay in step with dashboard/lib/job-links.ts.
"""
from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..models import JobCandidate
from . import ats_boards, linkedin_guest, yc
from .http import get, session

TRACKING = {"ref", "refid", "src", "source", "trk", "trackingid", "gclid", "fbclid", "gh_src", "lever-source",
            "lever-origin", "utm", "origin", "from", "referrer", "position", "pagenum", "eid", "trkinfo"}
GH_HOSTS = {"boards.greenhouse.io", "job-boards.greenhouse.io", "job-boards.eu.greenhouse.io", "boards.eu.greenhouse.io"}


def normalize_url(url: str) -> str:
    """https, lower-case host without www., no fragment, no trailing slash, tracking params dropped, rest sorted."""
    p = urlsplit(url.strip())
    host = (p.hostname or "").lower().removeprefix("www.")
    path = re.sub(r"/+$", "", p.path) or ""
    q = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=False)
               if not k.lower().startswith("utm_") and k.lower() not in TRACKING)
    return urlunsplit(("https", host, path, urlencode(q), ""))


def paste_id(url_norm: str) -> str:
    return hashlib.sha1(url_norm.encode("utf-8")).hexdigest()[:16]


def classify(url: str) -> dict:
    """{"site": linkedin|greenhouse|lever|ashby|yc|paste, "slug": .., "id": .., "job_id": "<source>:<id>"}."""
    n = normalize_url(url)
    p = urlsplit(n)
    host, parts, q = p.hostname or "", [x for x in p.path.split("/") if x], dict(parse_qsl(p.query))
    out = {"site": "paste", "slug": "", "id": "", "job_id": f"manual:{paste_id(n)}", "url_norm": n}

    def hit(site, slug, jid):
        return {**out, "site": site, "slug": slug, "id": jid, "job_id": f"{site}:{jid}"}

    if host.endswith("linkedin.com"):
        if q.get("currentJobId", "").isdigit():
            return hit("linkedin", "", q["currentJobId"])
        if len(parts) >= 3 and parts[:2] == ["jobs", "view"]:
            m = re.search(r"(\d{6,})$", parts[2])
            if m:
                return hit("linkedin", "", m.group(1))
    if host in GH_HOSTS:
        if len(parts) >= 3 and parts[1] == "jobs" and parts[2].isdigit():
            return hit("greenhouse", parts[0], parts[2])
        if parts[:2] == ["embed", "job_app"] and q.get("for") and q.get("token", "").isdigit():
            return hit("greenhouse", q["for"], q["token"])
    if host == "jobs.lever.co" and len(parts) >= 2 and re.fullmatch(r"[0-9a-f-]{36}", parts[1]):
        return hit("lever", parts[0], parts[1])
    if host == "jobs.ashbyhq.com" and len(parts) >= 2 and re.fullmatch(r"[0-9a-f-]{36}", parts[1]):
        return hit("ashby", parts[0], parts[1])
    if host == "ycombinator.com" and len(parts) >= 4 and parts[0] == "companies" and parts[2] == "jobs":
        m = re.match(r"([A-Za-z0-9]+)-", parts[3])
        if m:
            return hit("yc", parts[1], m.group(1))
    return out


def _slug_name(slug: str) -> str:
    return slug.replace("-", " ").replace("_", " ").title()


def _pasted(link: dict, cls: dict) -> JobCandidate:
    return JobCandidate(source="manual", source_id=cls["job_id"].split(":", 1)[1], company="", title="", location="",
                        url=link["url"], apply_url=link["url"], jd_text=link["jd_text"].strip())


def fetch_one(link: dict, s=None) -> tuple[JobCandidate | None, list[str], str]:
    """Returns (candidate, fields Claude must fill from the description, error). A pasted description is the
    fallback whenever the fetch fails."""
    s = s or session()
    cls = classify(link["url"])
    site, slug, jid = cls["site"], cls["slug"], cls["id"]
    c, err = None, ""
    try:
        if site == "linkedin":
            d = linkedin_guest.detail(jid, s)
            if "error" in d or not d.get("jd_text"):
                err = f"linkedin {jid}: {d.get('error', 'empty description')}"
            else:
                c = JobCandidate(source="linkedin", source_id=jid, company=d["company"], title=d["title"],
                                 location=d["location"], url=f"https://www.linkedin.com/jobs/view/{jid}/",
                                 apply_url=d.get("apply_url") or f"https://www.linkedin.com/jobs/view/{jid}/",
                                 remote="remote" in (d["location"] + " " + d["jd_text"][:300]).lower(),
                                 applicants=d.get("applicants", ""), criteria=d.get("criteria", {}), jd_text=d["jd_text"])
        elif site == "greenhouse":
            r = get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{jid}?content=true")
            if r is None or r.status_code != 200:
                err = f"greenhouse {slug}/{jid}: {'no response' if r is None else r.status_code}"
            else:
                j = r.json()
                c = ats_boards.gh_job(j.get("company_name") or _slug_name(slug), j)
                if j.get("company_name"):
                    slug = ""          # real name from the API: nothing to fill
        elif site == "lever":
            r = get(s, f"https://api.lever.co/v0/postings/{slug}/{jid}")
            if r is None or r.status_code != 200:
                err = f"lever {slug}/{jid}: {'no response' if r is None else r.status_code}"
            else:
                c = ats_boards.lever_job(_slug_name(slug), r.json())
        elif site == "ashby":
            r = get(s, ats_boards.ASHBY.format(slug=slug))
            j = next((x for x in r.json().get("jobs", []) if x.get("id") == jid), None) if r is not None and r.status_code == 200 else None
            if j is None:
                err = f"ashby {slug}/{jid}: {'not on the board' if r is not None and r.status_code == 200 else 'no response'}"
            else:
                c = ats_boards.ashby_job(_slug_name(slug), j)
        elif site == "yc":
            r = get(s, cls["url_norm"], retries=0)
            if r is None or r.status_code != 200:
                err = f"yc {jid}: {'no response' if r is None else r.status_code}"
            else:
                c = yc.job_from_page(cls["url_norm"], jid, slug, "", r.text)
    except Exception as e:  # one link must never kill the sprint
        err = f"{site}: {type(e).__name__}: {e}"
    if c is None:
        if (link.get("jd_text") or "").strip():
            return _pasted(link, cls), ["company", "title", "location"], ""
        return None, [], err or "this site can't be read automatically; paste the job description"
    need = [f for f in ("company", "title", "location") if not getattr(c, f)]
    if site in ("greenhouse", "lever", "ashby") and slug:
        need = ["company"] + [f for f in need if f != "company"]    # name guessed from the board slug
    return c, need, ""
