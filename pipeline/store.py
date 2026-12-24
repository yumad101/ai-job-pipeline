"""Where known jobs live. Supabase (REST) when SUPABASE_URL + SUPABASE_SERVICE_KEY are set, mirrored to
state/jobs.jsonl so dedupe still works when the database is unreachable."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .config import STATE

JOBS_FILE = STATE / "jobs.jsonl"
RUNS_FILE = STATE / "runs.jsonl"
MIRROR_FIELDS = ("id", "source", "source_id", "canonical_key", "jd_hash", "company", "company_slug", "title",
                 "location", "url", "apply_url", "posted_at", "first_seen_at", "status", "fit_score", "tailored",
                 "jd_excerpt", "run_id", "resume_path", "cover_letter_path", "tailoring_notes", "track")


class FileStore:
    def __init__(self, path: Path = JOBS_FILE):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _rows(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]

    def known_recent(self, days: int = 90) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        return [r for r in self._rows() if (r.get("first_seen_at") or "9") >= cutoff]

    def upsert_jobs(self, rows: list[dict]) -> None:
        existing = {r["id"]: r for r in self._rows()}
        for r in rows:
            slim = {k: r.get(k) for k in MIRROR_FIELDS}
            slim["jd_excerpt"] = (r.get("jd_text") or r.get("jd_excerpt") or "")[:2000]
            old = existing.get(slim["id"]) or {}
            if old.get("status") not in (None, "new") and slim.get("status") == "new":
                slim["status"] = old["status"]          # never regress a status the user set
            existing[slim["id"]] = {**old, **slim}
        self.path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in existing.values()) + "\n",
                             encoding="utf-8")

    def backlog(self, days: int = 14, min_fit: int = 40, limit: int = 25) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows = [r for r in self._rows() if not r.get("tailored") and (r.get("status") in (None, "new"))
                and (r.get("fit_score") or 0) >= min_fit and (r.get("first_seen_at") or "") >= cutoff]
        rows.sort(key=lambda r: -(r.get("fit_score") or 0))
        return rows[:limit]

    def insert_run(self, run: dict) -> None:
        with open(RUNS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(run, ensure_ascii=False) + "\n")

    def insert_duplicates(self, rows: list[dict]) -> None:
        pass  # kept only in the run summary for the file store

    def manual_links(self, request_id: str) -> list[dict]:
        raise RuntimeError("manual sprints need Supabase (SUPABASE_URL + SUPABASE_SERVICE_KEY): the links live there")

    def update_manual_link(self, link_id: str, **fields) -> None:
        raise RuntimeError("manual sprints need Supabase (SUPABASE_URL + SUPABASE_SERVICE_KEY)")


class SupabaseStore:
    def __init__(self, url: str, key: str, mirror: FileStore | None = None):
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        self.mirror = mirror or FileStore()

    def _req(self, method: str, path: str, **kw) -> requests.Response:
        r = requests.request(method, self.base + path, headers={**self.h, **kw.pop("headers", {})}, timeout=60, **kw)
        if r.status_code >= 300:
            raise RuntimeError(f"supabase {method} {path}: {r.status_code} {r.text[:300]}")
        return r

    def known_recent(self, days: int = 90) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows, offset = [], 0
        while True:
            r = self._req("GET", "/jobs", params={
                "select": "id,source,source_id,canonical_key,jd_hash,company_slug,title,status,first_seen_at,jd_excerpt,tailored",
                "first_seen_at": f"gte.{cutoff}", "order": "first_seen_at.desc", "offset": offset, "limit": 1000})
            batch = r.json()
            rows.extend(batch)
            if len(batch) < 1000:
                break
            offset += 1000
        return rows

    def backlog(self, days: int = 14, min_fit: int = 40, limit: int = 25) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        r = self._req("GET", "/jobs", params={
            "select": "*", "tailored": "eq.false", "status": "eq.new", "fit_score": f"gte.{min_fit}",
            "first_seen_at": f"gte.{cutoff}", "order": "fit_score.desc", "limit": limit})
        return r.json()

    def upsert_jobs(self, rows: list[dict]) -> None:
        payload = []
        for r in rows:
            p = {k: r.get(k) for k in MIRROR_FIELDS if k != "jd_excerpt"}
            p.update(jd_text=r.get("jd_text", ""), jd_excerpt=(r.get("jd_text") or "")[:2000],
                     remote=r.get("remote", False), salary_min=r.get("salary_min"), salary_max=r.get("salary_max"),
                     applicants=r.get("applicants", ""), criteria=r.get("criteria") or {},
                     fit_reasons=r.get("fit_reasons") or [], caveats=r.get("caveats") or [], track=r.get("track"),
                     requires_cover_letter=r.get("requires_cover_letter", "no"), resume_path=r.get("resume_path"),
                     cover_letter_path=r.get("cover_letter_path"), tailoring_notes=r.get("tailoring_notes"))
            payload.append(p)
        for i in range(0, len(payload), 100):
            self._req("POST", "/jobs?on_conflict=id", json=payload[i:i + 100],
                      headers={"Prefer": "resolution=merge-duplicates,return=minimal"})
        self.mirror.upsert_jobs(rows)

    def insert_run(self, run: dict) -> None:
        self._req("POST", "/runs", json=run, headers={"Prefer": "return=minimal"})
        self.mirror.insert_run(run)

    def manual_links(self, request_id: str) -> list[dict]:
        r = self._req("GET", "/manual_links", params={"select": "*", "request_id": f"eq.{request_id}",
                                                       "status": "eq.pending", "order": "created_at.asc"})
        return r.json()

    def update_manual_link(self, link_id: str, **fields) -> None:
        self._req("PATCH", "/manual_links", params={"id": f"eq.{link_id}"}, json=fields,
                  headers={"Prefer": "return=minimal"})

    # ---- application sheet (pipeline/sheets.py)
    SHEET_COLS = ("id,source,company,title,location,remote,url,apply_url,criteria,jd_text,cover_letter_path,hold_note,"
                  "referral_contact,apply_note,status,sheet_status")

    def applied_jobs(self) -> list[dict]:
        """Jobs the user applied to (any later status too), each with `applied_at` = its first applied-or-later event."""
        from .sheets import SYNCED
        status_in = f"in.({','.join(SYNCED)})"
        jobs = self._req("GET", "/jobs", params={"select": self.SHEET_COLS, "status": status_in}).json()
        first: dict[str, str] = {}
        offset = 0
        while True:
            batch = self._req("GET", "/job_events", params={"select": "job_id,at", "event": status_in,
                                                             "order": "at.asc", "offset": offset, "limit": 1000}).json()
            for e in batch:
                first.setdefault(e["job_id"], e["at"])
            if len(batch) < 1000:
                break
            offset += 1000
        return [{**j, "applied_at": first.get(j["id"])} for j in jobs]

    def mark_sheet_synced(self, job_id: str, status: str) -> None:
        self._req("PATCH", "/jobs", params={"id": f"eq.{job_id}"}, headers={"Prefer": "return=minimal"},
                  json={"sheet_status": status, "sheet_synced_at": datetime.now(timezone.utc).isoformat()})

    def insert_duplicates(self, rows: list[dict]) -> None:
        if rows:
            self._req("POST", "/duplicates", json=rows, headers={"Prefer": "return=minimal"})

    def closed_jobs(self, days: int = 7) -> list[dict]:
        """Jobs still marked closed whose `closed` event is in the last `days` days, with `closed_at` (latest)."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        events = self._req("GET", "/job_events", params={"select": "job_id,at", "event": "eq.closed",
                                                          "at": f"gte.{cutoff}", "order": "at.asc"}).json()
        last = {e["job_id"]: e["at"] for e in events}
        if not last:
            return []
        ids = ",".join(f'"{i}"' for i in last)
        jobs = self._req("GET", "/jobs", params={"select": "id,company,first_seen_at,status", "id": f"in.({ids})",
                                                 "status": "eq.closed"}).json()
        return [{**j, "closed_at": last[j["id"]]} for j in jobs]

    # ---- Storage: resumes bucket; object key = repo-relative path (e.g. out/2026-10-27/1411/01_x/Resume.pdf)
    MIME = {".pdf": "application/pdf", ".md": "text/markdown", ".tex": "application/x-tex"}

    def upload(self, local: Path, key: str) -> None:
        url = self.base.replace("/rest/v1", "") + f"/storage/v1/object/resumes/{key}"
        headers = {k: v for k, v in self.h.items() if k != "Content-Type"}
        headers.update({"x-upsert": "true", "Content-Type": self.MIME.get(local.suffix, "application/octet-stream")})
        r = requests.post(url, headers=headers, data=local.read_bytes(), timeout=60)
        if r.status_code >= 300:
            raise RuntimeError(f"storage upload {key}: {r.status_code} {r.text[:200]}")

    def list_keys(self, prefix: str) -> set[str]:
        url = self.base.replace("/rest/v1", "") + "/storage/v1/object/list/resumes"
        keys, offset = set(), 0
        while True:
            r = requests.post(url, headers=self.h, json={"prefix": prefix.rstrip("/") + "/", "limit": 1000, "offset": offset},
                              timeout=60)
            if r.status_code >= 300:
                raise RuntimeError(f"storage list {prefix}: {r.status_code} {r.text[:200]}")
            items = r.json()
            keys |= {f"{prefix.rstrip('/')}/{i['name']}" for i in items if i.get("id")}   # id is null for folders
            if len(items) < 1000:
                return keys
            offset += 1000


def get_store():
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_KEY")
    if url and key:
        return SupabaseStore(url, key)
    return FileStore()


def sql_literal(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (dict, list)):
        return "'" + json.dumps(v, ensure_ascii=False).replace("'", "''") + "'::jsonb"
    return "'" + str(v).replace("'", "''") + "'"


def upsert_sql(rows: list[dict], run: dict) -> str:
    """Fallback: SQL the routine can apply through the Supabase connector when env keys are absent."""
    cols = ["id", "source", "source_id", "canonical_key", "jd_hash", "company", "company_slug", "title", "location",
            "remote", "url", "apply_url", "posted_at", "first_seen_at", "salary_min", "salary_max", "applicants",
            "criteria", "jd_excerpt", "fit_score", "fit_reasons", "caveats", "track",
            "requires_cover_letter", "tailored", "resume_path", "cover_letter_path", "tailoring_notes", "status", "run_id"]
    out = ["begin;",
           "insert into runs (id, started_at, finished_at, source_stats, fetched, deduped, prefiltered, scored, tailored, overflow_count, errors) values ("
           + ", ".join(sql_literal(run.get(k)) for k in ("id", "started_at", "finished_at", "source_stats", "fetched", "deduped",
                                                        "prefiltered", "scored", "tailored", "overflow_count", "errors"))
           + ") on conflict (id) do nothing;"]
    for r in rows:
        # keep the SQL small: the routine pastes it into execute_sql, so full JDs would cost tokens.
        # Full JDs stay in out/<date>/*/Job_Description.md and work/candidates.json.
        excerpt = (r.get("jd_text") or r.get("jd_excerpt") or "")[:1500]
        r = {**r, "jd_excerpt": excerpt}
        vals = ", ".join(sql_literal(r.get(c)) for c in cols)
        upd = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in ("id", "first_seen_at", "status"))
        out.append(f"insert into jobs ({', '.join(cols)}) values ({vals}) on conflict (id) do update set {upd};")
    out.append("commit;")
    return "\n".join(out)
