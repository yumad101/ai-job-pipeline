import pytest

from pipeline.latex import brace_balance
from pipeline.render import DecisionError, render, validate
from pipeline.resume_lib import load_library

GOOD = {
    "experience": {"lumen": ["lumen.1", "lumen.3"], "harborview": ["harborview.1", "harborview.3"],
                   "brightleaf": ["brightleaf.1"]},
    "projects": {"transit": ["transit.1"], "recipe": []},
    "coursework": ["Data Structures and Algorithms"],
    "skills": [["Programming Languages", ["Python", "TypeScript"]], ["AI & ML", ["Claude Code", "RAG"]]],
    "leadership": None,
    "cover_letter": None,
}


def test_valid_decision_renders_balanced_tex():
    lib = load_library()
    tex = render(GOOD, lib)
    assert brace_balance(tex) == 0
    assert "Open Source Study Group" not in tex         # omitted when leadership is None
    assert "Relevant Coursework" in tex
    assert tex.count("\\resumeItem{") == 6
    assert "\\ifdefined\\pdfgentounicode" in tex        # XeTeX guard present in generated copies only


def test_unknown_bullet_key_is_rejected():
    lib = load_library()
    bad = {**GOOD, "experience": {"lumen": ["lumen.99"]}}
    probs = validate(bad, lib)
    assert any("lumen.99" in p for p in probs)
    with pytest.raises(DecisionError):
        render(bad, lib)


def test_invented_skill_is_rejected():
    lib = load_library()
    bad = {**GOOD, "skills": [["Frameworks", ["Kubernetes", "Rust"]]]}
    probs = validate(bad, lib)
    assert len([p for p in probs if "Kubernetes" in p or "Rust" in p]) == 2


def test_unknown_skills_label_is_rejected():
    lib = load_library()
    bad = {**GOOD, "skills": [["Things I Am Great At", ["Python"]]]}
    probs = validate(bad, lib)
    assert any("Things I Am Great At" in p and "label" in p for p in probs)
    with pytest.raises(DecisionError):
        render(bad, lib)
    ok = {**GOOD, "skills": [["  ai & ml ", ["Python"]]]}          # master labels match case-insensitively
    assert not [p for p in validate(ok, lib) if "label" in p]


def test_leadership_requires_reason_and_renders_named_org():
    lib = load_library()
    d = {**GOOD, "leadership": {"entries": {"osg_lead": ["osg_lead.2"]}, "reason": ""}}
    assert any("reason" in p for p in validate(d, lib))
    d["leadership"]["reason"] = "JD asks for event planning"
    tex = render(d, lib)
    assert "Open Source Study Group" in tex and "Organizer" in tex and "Peer Mentor" not in tex


def test_generated_copy_fixes_template_spacing_and_course_columns():
    lib = load_library()
    tex = render({**GOOD, "coursework": ["Advanced Machine Learning", "Statistical Machine Learning"]}, lib)
    assert "{#1\\vspace{-2pt}}" in tex and "{#1 \\vspace{-2pt}}" not in tex
    assert "\\begin{multicols}{2}" in tex
    tex8 = render({**GOOD, "coursework": lib.coursework}, lib)
    assert "\\begin{multicols}{4}" in tex8
