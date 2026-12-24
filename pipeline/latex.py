"""Small helpers for reading and writing the Jake Gutierrez template."""
from __future__ import annotations

import re


def read_group(s: str, i: int) -> tuple[str, int]:
    """s[i] must be '{'. Returns (content, index after the matching '}')."""
    assert s[i] == "{", f"expected '{{' at {i}, got {s[i]!r}"
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError("unbalanced braces")


def read_groups(s: str, i: int, n: int) -> tuple[list[str], int]:
    out = []
    for _ in range(n):
        while s[i].isspace():
            i += 1
        g, i = read_group(s, i)
        out.append(g)
    return out, i


def strip_latex(s: str) -> str:
    """Plain-text rendering of a bullet, for humans and for matching."""
    s = re.sub(r"\\textbf\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\emph\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\textit\{([^{}]*)\}", r"\1", s)
    s = s.replace(r"$\sim$", "~").replace("$|$", "|").replace(r"\%", "%").replace(r"\&", "&").replace(r"\$", "$")
    s = s.replace("--", "–").replace(r"\\", " ")
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", "", s)
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def escape_latex(s: str) -> str:
    repl = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
            "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(repl.get(c, c) for c in s)


def brace_balance(s: str) -> int:
    depth = 0
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "%":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return depth
