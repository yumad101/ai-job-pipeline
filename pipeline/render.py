"""Compose a tailored .tex from the master preamble + a validated decision."""
from __future__ import annotations

import copy
import re

from .latex import brace_balance, escape_latex
from .resume_lib import Library

TEMPLATE_SECTIONS = ("education", "coursework", "experience", "projects", "skills", "leadership", "certs")


class DecisionError(ValueError):
    pass


def validate(decision: dict, lib: Library) -> list[str]:
    """Return a list of problems (empty = ok). Unknown keys are the main thing we refuse."""
    probs: list[str] = []
    known = lib.all_bullet_keys()

    def check_keys(group: dict | None, where: str, valid_entries: dict):
        if not group:
            return
        for entry, keys in group.items():
            if entry not in valid_entries:
                probs.append(f"{where}: unknown entry '{entry}'")
                continue
            for k in keys or []:
                if k not in known or not k.startswith(entry + "."):
                    probs.append(f"{where}.{entry}: unknown bullet key '{k}'")

    check_keys(decision.get("experience"), "experience", lib.experience)
    check_keys(decision.get("projects"), "projects", lib.projects)
    lead = decision.get("leadership")
    if lead:
        check_keys(lead.get("entries"), "leadership", lib.leadership)
        if not lead.get("reason"):
            probs.append("leadership.reason is required when the section is included")
    for c in decision.get("coursework") or []:
        if c not in lib.coursework:
            probs.append(f"coursework: '{c}' is not in the master")
    allowed = lib.skill_items_lower()
    labels = {l.strip().lower() for l in lib.skills}
    for row in decision.get("skills") or []:
        if not (isinstance(row, (list, tuple)) and len(row) == 2):
            probs.append(f"skills: row must be [label, [items]] got {row!r}")
            continue
        if str(row[0]).strip().lower() not in labels:
            probs.append(f"skills: label '{row[0]}' is not a skills row label in the master")
        for item in row[1]:
            if item.lower() not in allowed:
                probs.append(f"skills.{row[0]}: '{item}' is not on the master skills lines")
    exp = decision.get("experience") or {}
    if not any(exp.values()):
        probs.append("experience: at least one entry with bullets is required")
    return probs


def _raw_skill_item(lib: Library, item: str) -> str:
    """Return the master's raw LaTeX spelling of a skill item (keeps \\& etc.)."""
    for raw in lib.skills_raw.values():
        for piece in re.split(r",(?![^(]*\))", raw):
            if piece.strip() and _plain(piece).lower() == item.lower():
                return piece.strip()
    return escape_latex(item)


def _plain(s: str) -> str:
    from .latex import strip_latex
    return strip_latex(s)


def _entry_block(e, keys: list[str], heading_cmd: str) -> str:
    if not keys:
        return ""
    head = "".join("{" + g + "}" for g in e.heading)
    lines = [f"  \\{heading_cmd}", f"      {head}" if heading_cmd == "resumeProjectHeading" else f"      {head}",
             "      \\resumeItemListStart"]
    for k in keys:
        lines.append(f"        \\resumeItem{{{e.bullets[k]}}}")
    lines.append("      \\resumeItemListEnd")
    return "\n".join(lines) + "\n"


def _course_cols(n: int) -> int:
    """Few courses in 4 narrow columns wrap mid-name and multicols splits the halves across columns."""
    return 2 if n <= 4 else 3 if n <= 6 else 4


def _engine_safe(preamble: str) -> str:
    """The template's glyphtounicode lines are pdfTeX-only; guard them so tectonic (XeTeX) compiles too.
    Only the generated copy is touched, never the master. Overleaf (pdfLaTeX) still takes the original path."""
    preamble = preamble.replace("\\input{glyphtounicode}", "\\ifdefined\\pdfgentounicode\\input{glyphtounicode}\\fi")
    preamble = preamble.replace("\n\\pdfgentounicode=1", "\n\\ifdefined\\pdfgentounicode\\pdfgentounicode=1\\fi")
    # The template's "{#1 \vspace{-2pt}}" leaves a space before the vspace; when a bullet exactly fills its
    # last line, that space wraps and leaves a blank line under the bullet. Drop the space.
    preamble = preamble.replace("{#1 \\vspace{-2pt}}", "{#1\\vspace{-2pt}}")
    return preamble


def render(decision: dict, lib: Library) -> str:
    probs = validate(decision, lib)
    if probs:
        raise DecisionError("; ".join(probs))
    d = copy.deepcopy(decision)
    parts = [_engine_safe(lib.preamble).rstrip() + "\n\n"]

    parts.append("%-----------EDUCATION-----------\n\\section{Education}" + lib.education.rstrip() + "\n\n")

    cw = d.get("coursework") or []
    if cw:
        items = "\n".join(f"                \\item {c}" for c in cw)
        parts.append(
            "%------RELEVANT COURSEWORK-------\n\\section{Relevant Coursework}\n"
            f"        \\begin{{multicols}}{{{_course_cols(len(cw))}}}\n            \\small\n"
            "            \\begin{itemize}[itemsep=-5pt, parsep=3pt]\n" + items + "\n"
            "            \\end{itemize}\n        \\end{multicols}\n        \\vspace*{2.0\\multicolsep}\n\n")

    exp = d.get("experience") or {}
    blocks = [_entry_block(lib.experience[k], exp.get(k) or [], "resumeSubheading")
              for k in lib.experience if exp.get(k)]
    parts.append("%-----------EXPERIENCE-----------\n\\section{Experience}\n  \\resumeSubHeadingListStart\n\n"
                 + "\n".join(blocks) + "  \\resumeSubHeadingListEnd\n\n")

    proj = d.get("projects") or {}
    pblocks = [_entry_block(lib.projects[k], proj.get(k) or [], "resumeProjectHeading")
               for k in lib.projects if proj.get(k)]
    if pblocks:
        parts.append("%-----------PROJECTS-----------\n\\section{Projects}\n    \\vspace{-5pt}\n"
                     "    \\resumeSubHeadingListStart\n" + "".join(pblocks) + "    \\resumeSubHeadingListEnd\n\n")

    rows = d.get("skills") or []
    if rows:
        lines = []
        for label, items in rows:
            raw_items = ", ".join(_raw_skill_item(lib, i) for i in items)
            lines.append(f"     \\textbf{{{escape_latex(label)}}}{{: {raw_items}}} \\\\")
        parts.append("%-----------PROGRAMMING SKILLS-----------\n\\section{Technical Skills}\n"
                     " \\begin{itemize}[leftmargin=0.15in, label={}]\n    \\small{\\item{\n"
                     + "\n".join(lines) + "\n    }}\n \\end{itemize}\n \\vspace{-6pt}\n\n")

    lead = d.get("leadership")
    if lead and any((lead.get("entries") or {}).values()):
        lblocks = [_entry_block(lib.leadership[k], lead["entries"].get(k) or [], "resumeSubheading")
                   for k in lib.leadership if lead["entries"].get(k)]
        parts.append("%-----------INVOLVEMENT---------------\n\\section{Leadership / Extracurricular}\n"
                     "    \\resumeSubHeadingListStart\n" + "".join(lblocks) + "    \\resumeSubHeadingListEnd\n\n")

    parts.append("%-----------Awards--------------\n\\section{Certifications \\& Awards}" + lib.certs.rstrip() + "\n\n")
    parts.append("\\end{document}\n")
    tex = "".join(parts)
    if brace_balance(tex) != 0:
        raise DecisionError("rendered .tex has unbalanced braces")
    return tex
