import json

import pipeline.run as run
import pipeline.runctx as runctx
from pipeline.models import JobCandidate
from pipeline.runctx import HARD_MAX, make_settings, select
from pipeline.sources import linkedin_guest, manual
from pipeline.sources.manual import classify, normalize_url, paste_id

P = {"daily_cap": 10, "lookback_hours": 26}


def test_normalize_drops_tracking_keeps_ids():
    assert normalize_url("HTTPS://www.LinkedIn.com/jobs/view/4000000123/?refId=abc&trackingId=x%3D&utm_source=y") == \
        "https://linkedin.com/jobs/view/4000000123"
    assert normalize_url("https://www.indeed.com/viewjob?jk=abc123&from=serp&vjs=3#frag") == \
        "https://indeed.com/viewjob?jk=abc123&vjs=3"
    assert normalize_url("https://jobs.lever.co/acme/1234/") == normalize_url("https://jobs.lever.co/acme/1234")


def test_classify_supported_sites():
    li = classify("https://www.linkedin.com/jobs/view/platform-engineer-1-at-fabrikam-4000000123?trk=x")
    assert (li["site"], li["id"], li["job_id"]) == ("linkedin", "4000000123", "linkedin:4000000123")
    assert classify("https://www.linkedin.com/jobs/search/?currentJobId=4000000123&keywords=ai")["job_id"] == "linkedin:4000000123"
    gh = classify("https://job-boards.greenhouse.io/acme/jobs/4000000456?gh_src=abc")
    assert (gh["site"], gh["slug"], gh["id"]) == ("greenhouse", "acme", "4000000456")
    assert classify("https://boards.greenhouse.io/embed/job_app?for=acme&token=123456")["job_id"] == "greenhouse:123456"
    uid = "0c5e1d2a-1111-2222-3333-444455556666"
    assert classify(f"https://jobs.lever.co/acme/{uid}/apply")["job_id"] == f"lever:{uid}"
    assert classify(f"https://jobs.ashbyhq.com/acme/{uid}/application")["job_id"] == f"ashby:{uid}"
    yc = classify("https://www.ycombinator.com/companies/acme/jobs/AbC123-founding-engineer")
    assert (yc["site"], yc["slug"], yc["id"]) == ("yc", "acme", "AbC123")


def test_classify_everything_else_needs_a_paste():
    for u in ("https://www.indeed.com/viewjob?jk=abc123", "https://www.glassdoor.com/job-listing/x-JV_IC1.htm?jl=99",
              "https://acme.wd5.myworkdayjobs.com/en-US/careers/job/Engineer_R123", "https://careers.example.com/jobs/listing/x/123?gh_jid=5"):
        c = classify(u)
        assert c["site"] == "paste" and c["job_id"] == f"manual:{paste_id(normalize_url(u))}"


LI_HTML = """<section class="top-card-layout"><h2 class="top-card-layout__title">Platform Engineer 1</h2>
<h4><div class="topcard__flavor-row"><span class="topcard__flavor"><a class="topcard__org-name-link">Fabrikam</a></span>
<span class="topcard__flavor topcard__flavor--bullet">Denver, CO</span></div></h4></section>
<div class="show-more-less-html__markup">Build real software with TypeScript.</div>"""


class _Resp:
    def __init__(self, text="", status=200, data=None):
        self.text, self.status_code, self._data = text, status, data

    def json(self):
        return self._data


def test_linkedin_detail_reads_top_card(monkeypatch):
    monkeypatch.setattr(linkedin_guest, "get", lambda s, url, **kw: _Resp(LI_HTML))
    d = linkedin_guest.detail("4000000123", s=object())
    assert (d["title"], d["company"], d["location"]) == ("Platform Engineer 1", "Fabrikam", "Denver, CO")
    assert "TypeScript" in d["jd_text"]


def test_fetch_one_paste_and_fallback(monkeypatch):
    c, need, err = manual.fetch_one({"url": "https://www.indeed.com/viewjob?jk=1", "jd_text": "  Junior engineer, Python  "})
    assert c.source == "manual" and c.jd_text == "Junior engineer, Python" and need == ["company", "title", "location"]
    c, need, err = manual.fetch_one({"url": "https://www.indeed.com/viewjob?jk=1", "jd_text": None})
    assert c is None and "paste" in err
    monkeypatch.setattr(manual, "get", lambda s, url, **kw: _Resp(status=404))
    c, need, err = manual.fetch_one({"url": "https://jobs.lever.co/acme/0c5e1d2a-1111-2222-3333-444455556666",
                                     "jd_text": "Fallback text"}, s=object())
    assert c.source == "manual" and not err          # fetch failed, pasted text used instead
    monkeypatch.setattr(manual, "get", lambda s, url, **kw: _Resp(data={
        "id": 77, "title": "AI Engineer", "location": {"name": "Remote"}, "content": "<p>LLMs</p>", "absolute_url": "u"}))
    c, need, err = manual.fetch_one({"url": "https://job-boards.greenhouse.io/acme-co/jobs/77"}, s=object())
    assert (c.id, c.company, need) == ("greenhouse:77", "Acme Co", ["company"])


def test_manual_settings_and_select_take_everything():
    s = make_settings(P, manual="0c5e1d2a-1111-2222-3333-444455556666")
    assert (s["mode"], s["max"], s["fit_floor"]) == ("manual", HARD_MAX, 0)
    try:
        make_settings(P, manual="x&status=eq.done")
        raise AssertionError("non-UUID accepted")
    except ValueError:
        pass
    picked, info = select({"a": 20, "b": 90, "c": None}, {}, {**s, "max": 3})
    assert picked == ["b", "a", "c"] and info["shortfall"] == 0


class FakeStore:
    def __init__(self, links, known):
        self.links, self.known, self.updates = links, known, []

    def manual_links(self, request_id):
        return self.links

    def known_recent(self, days=90):
        return self.known

    def update_manual_link(self, link_id, **f):
        self.updates.append((link_id, f))


def _cand(src, sid, company="Acme", title="Software Engineer", jd="Build things with Python and TypeScript."):
    return JobCandidate(source=src, source_id=sid, company=company, title=title, location="Remote", url=f"https://x/{sid}", jd_text=jd)


def test_cmd_manual_dedupes_and_reuses(tmp_path, monkeypatch):
    for name in ("CANDS", "MANUAL_LOG", "STATS"):
        monkeypatch.setattr(run, name, tmp_path / f"{name}.json")
    runctx.RUN_FILE.write_text(json.dumps({"run_id": "r1", "outdir": "out/x", "started_at": "t",
                                           "settings": make_settings(P, manual="0c5e1d2a-1111-2222-3333-444455556666")}))
    links = [{"id": f"L{i}", "url": f"https://x/{i}", "jd_text": None} for i in range(6)]
    results = {
        "https://x/0": (_cand("greenhouse", "1", title="Senior Staff Engineer"), [], ""),       # new; hard rules ignored
        "https://x/1": (_cand("linkedin", "2"), [], ""),                                     # known, tailored
        "https://x/2": (_cand("linkedin", "3", company="Beta", title="Data Engineer"), [], ""),  # known, untailored
        "https://x/3": (None, [], "can't be read"),                                          # failed
        "https://x/4": (_cand("manual", "p1", company="", title="", jd="Pasted JD text"), ["company", "title", "location"], ""),
        "https://x/5": (_cand("greenhouse", "1", title="Senior Staff Engineer"), [], ""),       # same job twice
    }
    monkeypatch.setattr(manual, "fetch_one", lambda link, s=None: results[link["url"]])
    monkeypatch.setattr("pipeline.sources.http.jitter", lambda *a: None)
    known = [{"id": "linkedin:2", "canonical_key": "x", "tailored": True, "status": "applied"},
             {"id": "linkedin:3", "canonical_key": "y", "tailored": False, "status": "new", "first_seen_at": "2026-10-01"}]
    store = FakeStore(links, known)
    monkeypatch.setattr("pipeline.store.get_store", lambda: store)
    run.cmd_manual(None)
    cands = {c["id"]: c for c in json.loads(run.CANDS.read_text())}
    assert set(cands) == {"greenhouse:1", "linkedin:3", "manual:p1"}
    assert cands["linkedin:3"]["first_seen_at"] == "2026-10-01"
    assert cands["greenhouse:1"]["prefilter_note"]          # title rule noted, not applied
    assert cands["manual:p1"]["needs_meta"] == ["company", "title", "location"]
    log = {e["link_id"]: e["status"] for e in json.loads(run.MANUAL_LOG.read_text())}
    assert log == {"L0": "pending", "L1": "duplicate", "L2": "pending", "L3": "failed", "L4": "pending", "L5": "duplicate"}
    assert runctx.settings()["max"] == 3


def test_meta_fills_pasted_fields():
    cands = [{**_cand("manual", "p1", company="", title="").to_dict(), "needs_meta": ["company", "title", "location"]}]
    dec = {"scores": [{"id": "manual:p1", "fit_score": 70, "meta": {"company": "Fabrikam", "title": "SWE I", "location": "Denver, CO"}}]}
    assert run._apply_meta(cands, dec)
    assert (cands[0]["company"], cands[0]["title"], cands[0]["canonical_key"]) == ("Fabrikam", "SWE I", "fabrikam|swe|denver co")
