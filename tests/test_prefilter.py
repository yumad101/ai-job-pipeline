from pipeline.config import load_prefs
from pipeline.cover_letter import detect
from pipeline.models import JobCandidate
from pipeline.prefilter import judge, years_required

P = load_prefs()
P_ALLOW = {**P, "locations": {**P["locations"], "mode": "allow"}}


def _c(title, loc="San Francisco, CA", jd="", remote=False, company="Acme"):
    return JobCandidate(source="x", source_id="1", company=company, title=title, location=loc, jd_text=jd, remote=remote)


def test_senior_and_intern_titles_drop():
    assert not judge(_c("Senior Software Engineer"), P).keep
    assert not judge(_c("Software Engineer Intern"), P).keep
    assert not judge(_c("Software Engineer II"), P).keep
    assert not judge(_c("Engineering Manager"), P).keep


def test_entry_titles_keep():
    assert judge(_c("Software Engineer, New Grad"), P).keep
    assert judge(_c("Forward Deployed Engineer"), P).keep
    assert judge(_c("Machine Learning Engineer"), P).keep
    assert judge(_c("Data Scientist", loc="San Jose, CA"), P).keep


def test_default_has_no_location_limit(monkeypatch):
    monkeypatch.delenv("RUN_LOCATIONS", raising=False)
    assert P["locations"]["mode"] == "any"
    assert judge(_c("Software Engineer", loc="Austin, TX"), P).keep
    assert judge(_c("Software Engineer", loc="London, UK"), P).keep


def test_run_locations_override(monkeypatch):
    monkeypatch.setenv("RUN_LOCATIONS", "New York, Seattle")
    assert judge(_c("Software Engineer", loc="New York, NY"), P).keep
    assert judge(_c("Software Engineer", loc="Seattle, WA"), P).keep
    assert not judge(_c("Software Engineer", loc="Austin, TX"), P).keep
    assert judge(_c("Software Engineer", loc="Austin, TX", remote=True), P).keep
    monkeypatch.setenv("RUN_LOCATIONS", "any")
    assert judge(_c("Software Engineer", loc="Austin, TX"), P).keep


def test_location_rules(monkeypatch):
    monkeypatch.delenv("RUN_LOCATIONS", raising=False)
    assert not judge(_c("Software Engineer", loc="Austin, TX"), P_ALLOW).keep
    assert judge(_c("Software Engineer", loc="Austin, TX", remote=True), P_ALLOW).keep
    assert judge(_c("Software Engineer", loc="Pleasanton, California"), P_ALLOW).keep
    assert judge(_c("Software Engineer", loc="In-Office", jd="Our office is in San Francisco. Hybrid."), P_ALLOW).keep
    assert not judge(_c("Software Engineer", loc="New York, NY"), P_ALLOW).keep
    assert not judge(_c("Forward Deployed Engineer", loc="New York, United States"), P_ALLOW).keep
    assert judge(_c("Forward Deployed Engineer", loc="United States"), P_ALLOW).keep
    assert judge(_c("Software Engineer", loc="San Francisco Bay Area"), P_ALLOW).keep
    assert judge(_c("Software Engineer", loc="Los Angeles, CA, US / Remote (US)", remote=True), P_ALLOW).keep
    assert not judge(_c("Software Engineer", loc="Los Angeles, California"), P_ALLOW).keep


def test_years_requirement():
    assert years_required("Requirements: 5+ years of professional experience in backend") == 5
    assert years_required("0-2 years of experience") == 0
    assert years_required("Minimum 3 years experience with Python") == 3
    assert not judge(_c("Software Engineer", jd="You have 4+ years of experience building APIs"), P).keep
    assert judge(_c("Software Engineer, New Grad", jd="4+ years of experience preferred"), P).keep


def test_cover_letter_detection():
    assert detect("Please include a cover letter with your application.") == "required"
    assert detect("A cover letter is optional but welcome.") == "encouraged"
    assert detect("Apply with your resume.") == "no"
