import json
from pathlib import Path

import pytest

import pipeline.build as build
import pipeline.run as run
from pipeline.resume_lib import load_library

DECISION = {
    "experience": {"lumen": ["lumen.1", "lumen.2"]}, "projects": {}, "coursework": [],
    "skills": [["Programming Languages", ["Python"]]], "leadership": None, "cover_letter": None,
}


def _fake_compile(pages):
    def compile_tex(tex, workdir, name="resume"):
        pdf = Path(workdir) / f"{name}.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        return pdf, pages, ""
    return compile_tex


def test_trims_exhausted_keeps_pdf_and_flags_over_one_page(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "compile_tex", _fake_compile(2))     # never fits
    r = build.build_one(DECISION, load_library(), {"trim_order": ["coursework"], "min_bullets_per_entry": 1}, tmp_path, "cv")
    assert r["compiled"] and r["pages"] == 2 and r["over_one_page"] is True
    assert (tmp_path / "cv.pdf").exists()


def test_one_page_is_not_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "compile_tex", _fake_compile(1))
    r = build.build_one(DECISION, load_library(), {"trim_order": []}, tmp_path, "cv")
    assert r["pages"] == 1 and r["over_one_page"] is False


def test_cmd_build_rejects_unknown_bullet_before_building(tmp_path, monkeypatch, capsys):
    work = tmp_path / "work"
    work.mkdir()
    cand = {"id": "c1", "company": "Acme", "title": "Engineer", "location": "Remote"}
    (work / "candidates.json").write_text(json.dumps([cand]))
    bad = {**DECISION, "id": "c1", "experience": {"lumen": ["lumen.99"]}}
    (work / "decisions.json").write_text(json.dumps({"scores": [{"id": "c1", "fit_score": 90}], "tailored": [bad]}))
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "CANDS", work / "candidates.json")
    monkeypatch.setattr(run, "DECISIONS", work / "decisions.json")
    monkeypatch.setattr(run, "SELECTED", work / "selected.json")
    monkeypatch.setattr(run, "BUILT", work / "built.json")
    with pytest.raises(SystemExit) as e:
        run.cmd_build(None)
    assert e.value.code == 2
    problems = json.loads((work / "decision_problems.json").read_text())
    assert any("lumen.99" in p for p in problems["c1"])
    assert not (work / "built.json").exists()                       # nothing was built
