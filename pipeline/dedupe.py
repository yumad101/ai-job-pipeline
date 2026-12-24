"""Three-key dedupe: exact source id, canonical company|title|location, and fuzzy JD match within a company."""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from .models import JobCandidate

FUZZY_THRESHOLD = 92


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").lower())[:2000]


def dedupe(cands: list[JobCandidate], known: list[dict]) -> tuple[list[JobCandidate], list[dict]]:
    """Returns (new_candidates, duplicate_records). `known` are rows from the store."""
    by_id = {k["id"] for k in known}
    by_key = {k.get("canonical_key"): k["id"] for k in known if k.get("canonical_key")}
    by_hash = {k.get("jd_hash"): k["id"] for k in known if k.get("jd_hash")}
    by_company: dict[str, list[dict]] = {}
    for k in known:
        if k.get("jd_excerpt"):
            by_company.setdefault(k.get("company_slug", ""), []).append(k)

    def best_first(c: JobCandidate) -> tuple:
        # prefer direct ATS postings over aggregators, then richer JDs
        rank = {"greenhouse": 0, "lever": 0, "ashby": 0, "linkedin": 1, "yc": 2, "adzuna": 3, "hn": 4}
        return (rank.get(c.source, 5), -len(c.jd_text))

    new: list[JobCandidate] = []
    dups: list[dict] = []
    seen_keys: dict[str, str] = {}
    seen_hash: dict[str, str] = {}
    batch_by_company: dict[str, list[JobCandidate]] = {}

    for c in sorted(cands, key=best_first):
        reason = None
        match = None
        if c.id in by_id:
            reason, match = "source_id", c.id
        elif c.canonical_key in by_key:
            reason, match = "canonical_key", by_key[c.canonical_key]
        elif c.jd_text and c.jd_hash in by_hash:
            reason, match = "jd_hash", by_hash[c.jd_hash]
        elif c.canonical_key in seen_keys:
            reason, match = "batch_canonical_key", seen_keys[c.canonical_key]
        elif c.jd_text and c.jd_hash in seen_hash:
            reason, match = "batch_jd_hash", seen_hash[c.jd_hash]
        else:
            txt = _norm(c.jd_text)
            if len(txt) > 300:
                for k in by_company.get(c.company_slug, []):
                    if fuzz.token_set_ratio(txt, _norm(k["jd_excerpt"])) >= FUZZY_THRESHOLD:
                        reason, match = "fuzzy_jd", k["id"]
                        break
                if not reason:
                    for other in batch_by_company.get(c.company_slug, []):
                        if fuzz.token_set_ratio(txt, _norm(other.jd_text)) >= FUZZY_THRESHOLD:
                            reason, match = "batch_fuzzy_jd", other.id
                            break
        if reason:
            dups.append({"job_id": c.id, "matched_job_id": match, "method": reason,
                         "company": c.company, "title": c.title, "source": c.source, "url": c.url})
            continue
        new.append(c)
        seen_keys[c.canonical_key] = c.id
        if c.jd_text:
            seen_hash[c.jd_hash] = c.id
        batch_by_company.setdefault(c.company_slug, []).append(c)
    return new, dups
