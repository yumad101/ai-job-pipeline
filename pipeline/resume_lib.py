"""Parse the master resume into a keyed library: the only material a tailored copy may use."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .config import MASTER_TEX
from .latex import read_group, read_groups, strip_latex

EDU_MARK = "%-----------EDUCATION-----------"

# Optional key overrides, matched on lower-cased names. Without a match the key is the first word of the
# company or project name ("Lumen Freight Labs" → "lumen"), so these only need entries when that word is
# ambiguous or you want a shorter key. Leadership entries are matched on the role line instead.
ENTRY_KEYS: dict[str, str] = {}
PROJECT_KEYS: dict[str, str] = {}
LEADERSHIP_KEYS = {
    "organizer": "osg_lead",
    "peer mentor": "osg_mentor",
}


@dataclass
class Entry:
    key: str
    heading: list[str]                 # the 4 (or 2 for projects) heading groups, raw LaTeX
    bullets: dict[str, str] = field(default_factory=dict)   # "key.n" → raw LaTeX

    def plain(self) -> dict:
        return {"key": self.key, "heading": [strip_latex(h) for h in self.heading],
                "bullets": {k: strip_latex(v) for k, v in self.bullets.items()}}


@dataclass
class Library:
    preamble: str
    education: str
    coursework: list[str]
    experience: dict[str, Entry]
    projects: dict[str, Entry]
    skills: dict[str, list[str]]       # label → items (plain text)
    skills_raw: dict[str, str]         # label → raw LaTeX item string
    leadership: dict[str, Entry]
    certs: str

    def all_bullet_keys(self) -> set[str]:
        keys = set()
        for group in (self.experience, self.projects, self.leadership):
            for e in group.values():
                keys |= set(e.bullets)
        return keys

    def skill_items_lower(self) -> set[str]:
        return {i.lower() for items in self.skills.values() for i in items}

    def to_plain(self) -> dict:
        return {
            "coursework": self.coursework,
            "experience": {k: e.plain() for k, e in self.experience.items()},
            "projects": {k: e.plain() for k, e in self.projects.items()},
            "skills": self.skills,
            "leadership": {k: e.plain() for k, e in self.leadership.items()},
        }

    def describe(self) -> str:
        p = self.to_plain()
        lines = ["# Resume library (pick keys from here; nothing else may appear on a tailored copy)", ""]
        for title, group in (("Experience", p["experience"]), ("Projects", p["projects"]), ("Leadership", p["leadership"])):
            lines.append(f"## {title}")
            for k, e in group.items():
                lines.append(f"### {k}: " + " | ".join(h for h in e["heading"] if h))
                for bk, txt in e["bullets"].items():
                    lines.append(f"- `{bk}` {txt}")
                lines.append("")
        lines.append("## Skills (items usable in `skills` rows)")
        for label, items in p["skills"].items():
            lines.append(f"- {label}: " + ", ".join(items))
        lines.append("")
        lines.append("## Coursework (names usable in `coursework`)")
        lines.append(", ".join(p["coursework"]))
        return "\n".join(lines)


def _section_body(tex: str, name_regex: str) -> str:
    m = re.search(r"\\section\{" + name_regex + r"\}", tex)
    if not m:
        return ""
    start = m.end()
    n = re.search(r"\\section\{|\\end\{document\}", tex[start:])
    return tex[start:start + n.start()] if n else tex[start:]


def _parse_entries(body: str, heading_cmd: str, ngroups: int, keymap: dict[str, str], key_from: int) -> dict[str, Entry]:
    entries: dict[str, Entry] = {}
    pos = 0
    while True:
        m = re.search(r"\\" + heading_cmd + r"\b", body[pos:])
        if not m:
            break
        i = pos + m.end()
        groups, i = read_groups(body, i, ngroups)
        # bullets until the next heading or the end of the list
        nxt = re.search(r"\\" + heading_cmd + r"\b|\\resumeSubHeadingListEnd", body[i:])
        chunk = body[i:i + nxt.start()] if nxt else body[i:]
        name = strip_latex(groups[key_from]).lower()
        key = None
        for needle, k in keymap.items():
            if needle in name:
                key = k
                break
        if key is None:
            key = re.sub(r"[^a-z0-9]+", "_", name).strip("_").split("_")[0] or f"e{len(entries)+1}"
        if key in entries:
            key = f"{key}{len(entries)+1}"
        e = Entry(key=key, heading=groups)
        n = 0
        j = 0
        while True:
            m2 = re.search(r"\\resumeItem\b", chunk[j:])
            if not m2:
                break
            k = j + m2.end()
            while chunk[k].isspace():
                k += 1
            txt, k = read_group(chunk, k)
            n += 1
            e.bullets[f"{key}.{n}"] = txt.strip()
            j = k
        entries[key] = e
        pos = i
    return entries


def _split_items(s: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for c in s:
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def load_library(tex: str | None = None) -> Library:
    tex = tex if tex is not None else MASTER_TEX.read_text(encoding="utf-8")
    if EDU_MARK not in tex:
        raise ValueError(f"master is missing the {EDU_MARK} marker")
    preamble = tex.split(EDU_MARK)[0]

    edu = _section_body(tex, "Education")
    coursework_body = _section_body(tex, "Relevant Coursework")
    coursework = [strip_latex(x) for x in re.findall(r"\\item\s+([^\n]+)", coursework_body)]

    exp = _parse_entries(_section_body(tex, "Experience"), "resumeSubheading", 4, ENTRY_KEYS, 0)
    proj_body = _section_body(tex, "Projects")
    projects = _parse_entries(proj_body, "resumeProjectHeading", 2, PROJECT_KEYS, 0)
    lead = _parse_entries(_section_body(tex, r"Leadership / Extracurricular"), "resumeSubheading", 4, LEADERSHIP_KEYS, 2)

    skills_body = _section_body(tex, "Technical Skills")
    skills, skills_raw = {}, {}
    for m in re.finditer(r"\\textbf\{([^{}]*)\}\{:\s*(.*?)\}\s*\\\\", skills_body, re.S):
        label = strip_latex(m.group(1))
        skills_raw[label] = m.group(2).strip()
        skills[label] = [strip_latex(x) for x in _split_items(m.group(2))]

    certs = _section_body(tex, r"Certifications \\& Awards")
    return Library(preamble=preamble, education=edu, coursework=coursework, experience=exp,
                   projects=projects, skills=skills, skills_raw=skills_raw, leadership=lead, certs=certs)


if __name__ == "__main__":
    lib = load_library()
    print(lib.describe())
    print(json.dumps({"keys": sorted(lib.all_bullet_keys())}, indent=1))
