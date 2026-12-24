"""Fallback decisions when no Claude session is available (local dry runs, tests).
Picks bullets by keyword overlap with the JD. Fit score = prescore. Never used for real tailoring if the
routine is doing its job; it exists so the whole chain can be exercised end to end."""
from __future__ import annotations

import re

from .cover_letter import detect
from .latex import strip_latex
from .prefilter import prescore
from .resume_lib import Library

TRACK_RE = {
    "ml": re.compile(r"machine learning|ml engineer|applied scientist|deep learning", re.I),
    "data": re.compile(r"data scientist|data analyst|analytics|data engineer|business intelligence", re.I),
    "swe": re.compile(r"software|full.?stack|backend|frontend|developer|forward deployed|ai engineer|solutions", re.I),
}
LEAD_RE = re.compile(r"mentor|lead a team|people management|manage a team|event planning|organiz(e|ing) events|"
                     r"community building|volunteer management|run programs|cross-functional leadership", re.I)


def _rank_bullets(bullets: dict[str, str], jd: str, n: int) -> list[str]:
    words = set(re.findall(r"[a-z][a-z0-9+#.-]{2,}", jd.lower()))
    scored = []
    for k, raw in bullets.items():
        toks = set(re.findall(r"[a-z][a-z0-9+#.-]{2,}", strip_latex(raw).lower()))
        scored.append((len(toks & words), -int(k.rsplit(".", 1)[1]), k))
    scored.sort(reverse=True)
    keep = [k for _, _, k in scored[:n]]
    return sorted(keep, key=lambda k: int(k.rsplit(".", 1)[1]))  # keep master order on the page


def track_of(title: str, jd: str) -> str:
    for t in ("ml", "data", "swe"):
        if TRACK_RE[t].search(title):
            return t
    for t in ("ml", "data", "swe"):
        if TRACK_RE[t].search(jd[:1500]):
            return t
    return "swe"


def decide(c: dict, lib: Library) -> tuple[dict, dict]:
    """Returns (score_entry, tailored_entry) for one candidate dict."""
    from .models import JobCandidate
    jc = JobCandidate.from_dict(c)
    jd = c.get("jd_text", "")
    track = track_of(c["title"], jd)
    score = {"id": c["id"], "fit_score": prescore(jc), "track": track,
             "reasons": ["heuristic keyword overlap"], "caveats": [], "requires_cover_letter": detect(jd)}
    # Works for any master: the first (most recent) experience gets the most bullets, the second a few, the
    # rest only on matching tracks. Projects and skill rows follow the master's own order.
    exp = {}
    for i, key in enumerate(lib.experience):
        n = (5 if track == "swe" else 4) if i == 0 else 3 if i == 1 else (2 if track in ("ml", "data") else 1)
        exp[key] = _rank_bullets(lib.experience[key].bullets, jd, n)
    proj = {}
    for i, key in enumerate(lib.projects):
        n = 3 if i == 0 else (2 if track in ("ml", "data") else 0)
        proj[key] = _rank_bullets(lib.projects[key].bullets, jd, n)
    rows = [(label, items) for label, items in lib.skills.items() if label.strip().lower() != "languages"]
    skills = [[label, items[:9]] for label, items in rows[:4]]
    coursework = lib.coursework if track in ("ml", "data") else [x for x in lib.coursework if "Data Structures" in x or "Machine Learning" in x]
    lead = None
    if LEAD_RE.search(jd) and lib.leadership:
        lead = {"entries": {k: [next(iter(e.bullets))] for k, e in lib.leadership.items() if e.bullets},
                "reason": "JD mentions leadership/mentoring/events"}
    tailored = {"id": c["id"], "experience": exp, "projects": proj, "coursework": coursework, "skills": skills,
                "leadership": lead, "cover_letter": None, "notes": f"heuristic {track} composition"}
    return score, tailored
