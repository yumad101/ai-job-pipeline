from pipeline.dedupe import dedupe
from pipeline.models import JobCandidate

JD = ("We are looking for a software engineer to build AI agents. You will work with Python, TypeScript and LLM APIs. "
      "Requirements: 1+ years of experience, strong fundamentals, curiosity. Benefits: equity, health, 401k. ") * 6


def _c(source, sid, company="Acme", title="Software Engineer", loc="San Francisco, CA", jd=JD):
    return JobCandidate(source=source, source_id=sid, company=company, title=title, location=loc, jd_text=jd)


def test_same_job_on_two_sources_collapses_to_one():
    cands = [_c("linkedin", "1"), _c("greenhouse", "99")]
    new, dups = dedupe(cands, known=[])
    assert len(new) == 1 and new[0].source == "greenhouse"       # direct ATS preferred
    assert dups[0]["method"] == "batch_canonical_key"


def test_known_source_id_is_skipped():
    c = _c("linkedin", "1")
    new, dups = dedupe([c], known=[{"id": "linkedin:1", "canonical_key": "x", "jd_hash": "y", "company_slug": "acme"}])
    assert new == [] and dups[0]["method"] == "source_id"


def test_repost_with_new_id_and_slightly_different_title_is_fuzzy_matched():
    old = _c("linkedin", "1", title="Software Engineer (New Grad)")
    known = [{"id": old.id, "canonical_key": old.canonical_key, "jd_hash": old.jd_hash, "company_slug": old.company_slug,
              "jd_excerpt": old.jd_text[:2000]}]
    repost = _c("linkedin", "2", title="Software Engineer, Early Career", jd=JD.replace("curiosity", "drive"))
    new, dups = dedupe([repost], known)
    assert new == [] and dups[0]["method"] in ("canonical_key", "fuzzy_jd")


def test_different_roles_at_same_company_both_survive():
    cands = [_c("ashby", "a", title="Software Engineer"), _c("ashby", "b", title="Data Scientist",
                                                             jd="Statistics, experiments, SQL, dashboards. " * 40)]
    new, dups = dedupe(cands, known=[])
    assert len(new) == 2 and dups == []


def test_second_run_same_day_yields_nothing_new():
    cands = [_c("linkedin", "1"), _c("ashby", "b", title="Data Scientist")]
    new1, _ = dedupe(cands, known=[])
    known = [{"id": c.id, "canonical_key": c.canonical_key, "jd_hash": c.jd_hash, "company_slug": c.company_slug,
              "jd_excerpt": c.jd_text[:2000]} for c in new1]
    new2, dups2 = dedupe(cands, known)
    assert new2 == [] and len(dups2) == 2
