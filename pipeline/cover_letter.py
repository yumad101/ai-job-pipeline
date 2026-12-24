"""Detect whether a posting asks for a cover letter, and render one from Claude's text."""
from __future__ import annotations

import re
from datetime import date

from .latex import escape_latex

REQUIRED_RE = re.compile(r"cover letter[^.\n]{0,80}(required|must|mandatory)|"
                         r"(required|must|please)[^.\n]{0,80}cover letter|"
                         r"(include|submit|attach|along with)[^.\n]{0,40}cover letter", re.I)
MENTION_RE = re.compile(r"cover letter", re.I)


def detect(jd: str) -> str:
    if not jd:
        return "no"
    if REQUIRED_RE.search(jd):
        return "required"
    if MENTION_RE.search(jd):
        return "encouraged"
    return "no"


def render_markdown(body: str, company: str, title: str, cand: dict, when: date | None = None) -> str:
    when = when or date.today()
    contact = [cand.get(k) for k in ("name", "city", "phone", "email") if cand.get(k)]   # phone is optional
    head = ("  \n".join(contact) + "\n\n"
            f"{when.strftime('%B %-d, %Y')}\n\nHiring Manager  \n{company}\n\n")
    return head + body.strip() + "\n"


LETTER_TEX = r"""\documentclass[11pt,letterpaper]{article}
\usepackage[margin=1in]{geometry}
\usepackage[hidelinks]{hyperref}
\usepackage{parskip}
\pagestyle{empty}
\begin{document}
\noindent\textbf{%(name)s}\\
%(city)s\\
%(phone)s\href{mailto:%(email)s}{%(email)s}

\vspace{1em}\noindent %(date)s

\vspace{1em}\noindent Hiring Manager\\
%(company)s

\vspace{1em}
%(body)s
\end{document}
"""


def render_tex(body: str, company: str, cand: dict, when: date | None = None) -> str:
    when = when or date.today()
    paras = [escape_latex(p.strip()) for p in re.split(r"\n\s*\n", body.strip()) if p.strip()]
    return LETTER_TEX % {"name": escape_latex(cand["name"]), "city": escape_latex(cand["city"]),
                         "phone": (escape_latex(cand["phone"]) + "\\\\\n") if cand.get("phone") else "", "email": cand["email"],
                         "date": when.strftime("%B %-d, %Y"), "company": escape_latex(company),
                         "body": "\n\n".join(paras)}
