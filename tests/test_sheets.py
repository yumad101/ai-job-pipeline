import pytest

import pipeline.run as run
from pipeline import sheets
from pipeline.sheets import HEADERS, ID_HEADER, SheetLayoutError, sync


def job(**kw):
    base = {"id": "linkedin:1", "source": "linkedin", "company": "Northwind Robotics", "title": "AI Engineer",
            "location": "Springfield, CA", "remote": False, "url": "https://www.linkedin.com/jobs/view/1/",
            "apply_url": None, "criteria": {"Industries": "Software Development", "Employment type": "Full-time"},
            "jd_text": "This role is hybrid, 3 days in office.", "cover_letter_path": None, "hold_note": None,
            "referral_contact": None, "apply_note": None, "status": "applied", "sheet_status": None,
            "applied_at": "2026-10-28T21:34:57+00:00"}
    return {**base, **kw}


class FakeStore:
    def __init__(self, jobs):
        self.jobs, self.marked = jobs, []

    def applied_jobs(self):
        return self.jobs

    def mark_sheet_synced(self, job_id, status):
        self.marked.append((job_id, status))


class FakeClient:
    def __init__(self, values):
        self.values, self.updates, self.appends = values, [], []

    def get(self, rng):
        return self.values

    def update(self, data):
        self.updates.extend(data)

    def append(self, rng, rows):
        self.appends.append((rng, rows))


OLD = ["Contoso Health (sample)", "Analyst Intern", "Healthcare", "Springfield", "Hybrid", "Internship", "", "1/31/2025",
       "LinkedIn, Workday", "https://careers.example.com/job/R1", "", "Ghosted", ""]


def test_platform_names_the_finding_site_and_the_application_site():
    assert sheets.platform("linkedin", "https://www.linkedin.com/jobs/view/1") == "LinkedIn"
    assert sheets.platform("linkedin", "https://jobs.ashbyhq.com/acme/x") == "LinkedIn, Company Website"
    assert sheets.platform("linkedin", "https://acme.wd5.myworkdayjobs.com/x") == "LinkedIn, Workday"
    assert sheets.platform("yc", "https://www.ycombinator.com/companies/x/jobs/y") == "Y Combinator"
    assert sheets.platform("greenhouse", "https://job-boards.greenhouse.io/a/jobs/1") == "Company Website"


def test_work_type_job_type_and_referral():
    assert sheets.work_type(True, "", "") == "Remote"
    assert sheets.work_type(False, "Remote, US", "") == "Remote"
    assert sheets.work_type(False, "NYC", "Hybrid schedule") == "Hybrid"
    assert sheets.work_type(False, "NYC", "Work on-site with the team") == "In Person"
    assert sheets.work_type(False, "NYC", "Great team") == ""
    assert sheets.job_type({"Employment type": "Full-time"}) == "Full Time"
    assert sheets.job_type({"Employment type": "Volunteer"}) == "Volunteer"
    assert sheets.job_type({}) == ""
    assert sheets.referral({"hold_note": "Waiting for referral: Jordan K"}) == "Jordan K"
    assert sheets.referral({"hold_note": "Following up"}) == ""
    assert sheets.referral({"referral_contact": "Sam", "hold_note": "Waiting for referral: Jordan"}) == "Sam"


def test_applied_date_is_pacific():
    assert sheets.applied_date("2026-11-11T19:06:29.99386+00:00") == "11/11/2026"
    assert sheets.applied_date("2026-11-10T00:37:52+00:00") == "11/9/2026"     # 4:37 pm PT the day before


def test_row_for_fills_every_column():
    r = sheets.row_for(job(apply_note="=great team", cover_letter_path="out/x/Cover.pdf"))
    assert r == ["Northwind Robotics", "AI Engineer", "Software Development", "Springfield, CA", "Hybrid", "Full Time", "",
                 "10/28/2026", "LinkedIn", "https://www.linkedin.com/jobs/view/1/", "Yes", "Applied and Waiting",
                 "'=great team", "linkedin:1"]


def test_new_job_is_appended_after_the_last_row_and_header_gets_id_column():
    client = FakeClient([HEADERS, OLD])
    store = FakeStore([job()])
    c = sync(store, client, "Applications")
    assert c == {"added": 1, "updated": 0, "linked": 0, "unchanged": 0}
    assert client.updates == [("'Applications'!N1", [[ID_HEADER]])]
    rng, rows = client.appends[0]
    assert rng == "'Applications'!A3" and rows[0][0] == "Northwind Robotics" and rows[0][13] == "linkedin:1"
    assert store.marked == [("linkedin:1", "applied")]


def test_status_change_rewrites_only_response_status():
    row = sheets.row_for(job())
    client = FakeClient([HEADERS + [ID_HEADER], OLD, row])
    store = FakeStore([job(status="rejected", sheet_status="applied")])
    c = sync(store, client, "Applications")
    assert c["updated"] == 1 and not client.appends
    assert client.updates == [("'Applications'!L3", [["Rejected me"]])]
    assert store.marked == [("linkedin:1", "rejected")]


def test_hand_edit_survives_when_status_is_unchanged():
    row = sheets.row_for(job())
    row[11] = "Ghosted"
    client = FakeClient([HEADERS + [ID_HEADER], row])
    store = FakeStore([job(sheet_status="applied")])
    assert sync(store, client, "Applications")["unchanged"] == 1
    assert not client.updates and not client.appends and not store.marked


def test_hand_added_row_is_linked_by_link_not_duplicated():
    hand = ["Northwind Robotics", "AI Eng", "", "", "", "", "", "10/29/2026", "LinkedIn",
            "https://linkedin.com/jobs/view/1?trk=abc", "", "Emailed Back", "mine"]
    client = FakeClient([HEADERS, hand])
    store = FakeStore([job()])
    c = sync(store, client, "Applications")
    assert c["linked"] == 1 and c["added"] == 0 and not client.appends
    assert ("'Applications'!N2", [["linkedin:1"]]) in client.updates
    assert not any(r.endswith(("L2",)) for r, _ in client.updates)


def test_same_company_and_title_from_a_year_ago_is_a_new_row():
    old = ["Northwind Robotics", "AI Engineer", "", "", "", "", "", "5/20/2025", "", "", "", "Rejected me", ""]
    close = ["Northwind Robotics", "AI Engineer", "", "", "", "", "", "10/30/2026", "", "", "", "Applied and Waiting", ""]
    assert sync(FakeStore([job()]), FakeClient([HEADERS, old]), "Applications")["added"] == 1
    assert sync(FakeStore([job()]), FakeClient([HEADERS, close]), "Applications")["linked"] == 1


def test_wrong_header_writes_nothing():
    client = FakeClient([["Company", "Role"], OLD])
    with pytest.raises(SheetLayoutError):
        sync(FakeStore([job()]), client, "Applications")
    assert not client.updates and not client.appends


def test_dry_run_writes_nothing(capsys):
    client = FakeClient([HEADERS, OLD])
    store = FakeStore([job()])
    assert sync(store, client, "Applications", dry_run=True)["added"] == 1
    assert not client.updates and not client.appends and not store.marked
    assert "Northwind Robotics | AI Engineer" in capsys.readouterr().out


def test_cli_skips_without_a_key(monkeypatch, capsys):
    monkeypatch.delenv("GOOGLE_SA_JSON", raising=False)
    run.main(["sheet-sync"])
    assert "skipping sheet sync" in capsys.readouterr().out


def test_closed_line_counts_and_median_days():
    from pipeline.summary import closed_line
    assert closed_line([]) is None
    closed = [{"first_seen_at": "2026-11-10T14:00:00+00:00", "closed_at": "2026-11-11T14:00:00+00:00"},
              {"first_seen_at": "2026-11-08T14:00:00+00:00", "closed_at": "2026-11-11T14:00:00+00:00"},
              {"first_seen_at": "2026-11-11T14:00:00+00:00", "closed_at": "2026-11-13T14:00:00+00:00"}]
    assert closed_line(closed) == "closed before applying: 3 this week · median 2d from found to closed"
