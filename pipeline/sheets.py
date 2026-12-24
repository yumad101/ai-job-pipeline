"""Copies applications from Job Quest into the user's tracking sheet (GOOGLE_SHEET_ID → Applications tab).

One row per job the user applied to. A row is written once, when it is added; afterwards only Response Status
(column L) changes, and only when the job's status in Job Quest differs from what the last sync pushed
(`jobs.sheet_status`). Anything edited by hand in the sheet therefore survives. Column N holds the Job Quest id
so rows still match after the sheet is sorted.
"""
from __future__ import annotations

import base64
import json
import os
import re
from datetime import date, datetime
from urllib.parse import quote, urlparse

import requests

from .config import TZ

HEADERS = ["Company", "Position", "Industry", "Location", "Work Type", "Job Type", "Referral Contact", "Date Applied",
           "Platform", "Link (if possible)", "Cover Letter?", "Response Status", "Notes"]
ID_HEADER = "Job Quest ID"
SYNCED = ("applied", "interview", "rejected", "offer")
STATUS_WORDS = {"applied": "Applied and Waiting", "interview": "Interviewing", "rejected": "Rejected me", "offer": "Offer"}
SOURCE_LABEL = {"linkedin": "LinkedIn", "yc": "Y Combinator", "hn": "Hacker News", "adzuna": "Adzuna"}
JOB_TYPES = {"full-time": "Full Time", "part-time": "Part Time", "internship": "Internship", "contract": "Contract",
             "temporary": "Temporary"}
NAME_MATCH_DAYS = 7          # a hand-added row with the same company + position counts only if its date is this close


class SheetLayoutError(RuntimeError):
    pass


# ---- column values -------------------------------------------------------------------------------------------

def _site(link: str) -> str:
    host = urlparse(link).netloc.lower()
    if not host:
        return ""
    if "workday" in host:
        return "Workday"
    if host.endswith("linkedin.com"):
        return "LinkedIn"
    if host.endswith("ycombinator.com"):
        return "Y Combinator"
    return "Company Website"


def platform(source: str, link: str) -> str:
    """Where the job was found, then where the application went when that's a different site: "LinkedIn, Workday"."""
    parts = [SOURCE_LABEL[source]] if source in SOURCE_LABEL else []
    site = _site(link)
    if site and site not in parts:
        parts.append(site)
    return ", ".join(parts)


def work_type(remote: bool | None, location: str, jd_text: str) -> str:
    if remote or "remote" in (location or "").lower():
        return "Remote"
    t = (jd_text or "").lower()
    if "hybrid" in t:
        return "Hybrid"
    if re.search(r"\b(on-?site|in-office|in office|in-person|in person)\b", t):
        return "In Person"
    return ""


def job_type(criteria: dict | None) -> str:
    raw = ((criteria or {}).get("Employment type") or "").strip()
    return JOB_TYPES.get(raw.lower(), raw)


def referral(job: dict) -> str:
    if job.get("referral_contact"):
        return job["referral_contact"]
    m = re.match(r"^Waiting for referral:\s*(.+)$", job.get("hold_note") or "")
    return m.group(1).strip() if m else ""


def applied_date(at: str | None) -> str:
    """ISO timestamp → Pacific-time M/D/YYYY, the format the sheet already uses."""
    if not at:
        return ""
    d = datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(TZ)
    return f"{d.month}/{d.day}/{d.year}"


def _cell(v: str) -> str:
    # Cells are written USER_ENTERED (so dates and links work); keep text like "+1 role" from becoming a formula.
    v = str(v or "").strip()
    return "'" + v if v[:1] in ("=", "+", "@") else v


def row_for(job: dict) -> list[str]:
    link = job.get("apply_url") or job.get("url") or ""
    return [_cell(v) for v in (
        job.get("company"), job.get("title"), (job.get("criteria") or {}).get("Industries", ""), job.get("location"),
        work_type(job.get("remote"), job.get("location") or "", job.get("jd_text") or ""), job_type(job.get("criteria")),
        referral(job), applied_date(job.get("applied_at")), platform(job.get("source") or "", link), link,
        "Yes" if job.get("cover_letter_path") else "", STATUS_WORDS[job["status"]], job.get("apply_note"), job["id"],
    )]


# ---- matching ------------------------------------------------------------------------------------------------

def norm_link(u: str) -> str:
    p = urlparse((u or "").strip())
    host = p.netloc.lower().removeprefix("www.")
    return f"{host}{p.path.rstrip('/')}" if host else ""


def _name_key(company: str, title: str) -> str:
    return re.sub(r"\s+", " ", f"{company}|{title}".lower()).strip()


def _parse_date(s: str) -> date | None:
    try:
        return datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


# ---- Google Sheets API ---------------------------------------------------------------------------------------

def load_credentials() -> dict:
    """GOOGLE_SA_JSON holds the service-account key, as raw JSON or base64."""
    raw = os.environ["GOOGLE_SA_JSON"].strip()
    return json.loads(raw if raw.startswith("{") else base64.b64decode(raw))


class SheetsClient:
    API = "https://sheets.googleapis.com/v4/spreadsheets"

    def __init__(self, sheet_id: str, info: dict):
        from google.oauth2 import service_account
        self.sheet_id = sheet_id
        self.creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/spreadsheets"])

    def _req(self, method: str, path: str, **kw) -> dict:
        from google.auth.transport.requests import Request
        if not self.creds.valid:
            self.creds.refresh(Request())
        r = requests.request(method, f"{self.API}/{self.sheet_id}{path}", timeout=60,
                             headers={"Authorization": f"Bearer {self.creds.token}"}, **kw)
        if r.status_code >= 300:
            raise RuntimeError(f"sheets {method} {path}: {r.status_code} {r.text[:300]}")
        return r.json()

    def get(self, rng: str) -> list[list[str]]:
        return self._req("GET", f"/values/{quote(rng, safe='')}").get("values", [])

    def update(self, data: list[tuple[str, list[list[str]]]]) -> None:
        self._req("POST", "/values:batchUpdate", json={
            "valueInputOption": "USER_ENTERED", "data": [{"range": r, "values": v} for r, v in data]})

    def append(self, rng: str, rows: list[list[str]]) -> None:
        self._req("POST", f"/values/{quote(rng, safe='')}:append", json={"values": rows},
                  params={"valueInputOption": "USER_ENTERED", "insertDataOption": "OVERWRITE"})


# ---- sync ----------------------------------------------------------------------------------------------------

def sync(store, client, tab: str, dry_run: bool = False) -> dict:
    """Add rows for new applications and refresh Response Status where Job Quest's status changed.

    Returns counts: added, updated, linked (hand-added rows matched to a job and given its id), unchanged."""
    t = "'" + tab.replace("'", "''") + "'"
    values = client.get(f"{t}!A1:N")
    header = [c.strip() for c in (values[0] if values else [])]
    if header[:len(HEADERS)] != HEADERS:
        raise SheetLayoutError(f"row 1 of '{tab}' is not the expected header {HEADERS}; got {header[:len(HEADERS)]}. "
                               "Nothing was written.")
    writes: list[tuple[str, list[list[str]]]] = []
    if len(header) <= len(HEADERS) or header[len(HEADERS)] != ID_HEADER:
        writes.append((f"{t}!N1", [[ID_HEADER]]))

    by_id: dict[str, int] = {}
    by_link: dict[str, int] = {}
    by_name: dict[str, list[tuple[int, date | None]]] = {}
    for n, r in enumerate(values[1:], start=2):
        r = r + [""] * (14 - len(r))
        if r[13].strip():
            by_id[r[13].strip()] = n
            continue
        if norm_link(r[9]):
            by_link.setdefault(norm_link(r[9]), n)
        by_name.setdefault(_name_key(r[0], r[1]), []).append((n, _parse_date(r[7])))

    def find_hand_row(row: list[str]) -> int | None:
        n = by_link.get(norm_link(row[9])) if norm_link(row[9]) else None
        if n is None:
            mine = _parse_date(row[7])
            for cand, d in by_name.get(_name_key(row[0], row[1]), []):
                if mine and d and abs((d - mine).days) <= NAME_MATCH_DAYS:
                    n = cand
                    break
        return n

    jobs = sorted(store.applied_jobs(), key=lambda j: j.get("applied_at") or "")
    new_rows: list[list[str]] = []
    done: list[dict] = []
    counts = {"added": 0, "updated": 0, "linked": 0, "unchanged": 0}
    claimed: set[int] = set(by_id.values())
    for j in jobs:
        row = row_for(j)
        n = by_id.get(j["id"])
        if n is None:
            hand = find_hand_row(row)
            if hand is not None and hand not in claimed:
                # A row the user added by hand: tag it with the id and leave their cells alone.
                claimed.add(hand)
                writes.append((f"{t}!N{hand}", [[j["id"]]]))
                counts["linked"] += 1
                done.append(j)
            else:
                new_rows.append(row)
                counts["added"] += 1
                done.append(j)
            continue
        if j["status"] != j.get("sheet_status"):
            writes.append((f"{t}!L{n}", [[STATUS_WORDS[j["status"]]]]))
            counts["updated"] += 1
            done.append(j)
        else:
            counts["unchanged"] += 1

    if dry_run:
        for r in new_rows:
            print("  + " + " | ".join(r))
        for rng, v in writes:
            print(f"  ~ {rng} = {v[0][0]}")
        return counts
    if writes:
        client.update(writes)
    if new_rows:
        client.append(f"{t}!A{len(values) + 1}", new_rows)
    for j in done:
        store.mark_sheet_synced(j["id"], j["status"])
    return counts
