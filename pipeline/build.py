"""Compile a tailored .tex with tectonic and trim until it fits on one page."""
from __future__ import annotations

import copy
import shutil
import subprocess
import tempfile
from pathlib import Path

from .render import render
from .resume_lib import Library


def tectonic_path() -> str | None:
    for cand in (shutil.which("tectonic"), str(Path.home() / ".local/bin/tectonic")):
        if cand and Path(cand).exists():
            return cand
    return None


def compile_tex(tex: str, workdir: Path, name: str = "resume") -> tuple[Path | None, int | None, str]:
    """Returns (pdf_path, page_count, log). pdf_path None when tectonic is missing or failed."""
    tp = tectonic_path()
    src = workdir / f"{name}.tex"
    src.write_text(tex, encoding="utf-8")
    if not tp:
        return None, None, "tectonic not installed"
    proc = subprocess.run([tp, "--keep-logs", "-o", str(workdir), str(src)],
                          capture_output=True, text=True, timeout=300)
    pdf = workdir / f"{name}.pdf"
    if proc.returncode != 0 or not pdf.exists():
        return None, None, (proc.stdout + proc.stderr)[-4000:]
    try:
        from pypdf import PdfReader
        pages = len(PdfReader(str(pdf)).pages)
    except Exception as e:  # pragma: no cover
        return pdf, None, f"page count failed: {e}"
    return pdf, pages, proc.stdout[-2000:]


def _apply_trim(d: dict, step: str, min_bullets: int) -> bool:
    """Mutate d according to one trim step. Returns True if something changed."""
    if step == "coursework":
        if d.get("coursework"):
            d["coursework"] = []
            return True
    elif step == "languages_row":
        rows = d.get("skills") or []
        new = [r for r in rows if r[0].strip().lower() != "languages"]
        if len(new) != len(rows):
            d["skills"] = new
            return True
    elif step.endswith("_project"):          # "<project key>_project" drops that project
        key = step[: -len("_project")]
        if (d.get("projects") or {}).get(key):
            d["projects"][key] = []
            return True
    elif step == "leadership_bullets":
        lead = d.get("leadership")
        if lead:
            changed = False
            for k, keys in (lead.get("entries") or {}).items():
                if len(keys) > 1:
                    lead["entries"][k] = keys[:1]
                    changed = True
            return changed
    elif step == "leadership_section":
        if d.get("leadership"):
            d["leadership"] = None
            d.setdefault("_notes", []).append("Leadership dropped for one-page fit")
            return True
    elif step.endswith("_last_bullet"):
        entry = step[: -len("_last_bullet")]
        keys = (d.get("experience") or {}).get(entry) or []
        if len(keys) > min_bullets:
            d["experience"][entry] = keys[:-1]
            return True
    return False


def build_one(decision: dict, lib: Library, prefs: dict, outdir: Path, name: str) -> dict:
    """Render + compile, trimming in prefs['trim_order'] until one page. Returns a result dict."""
    outdir.mkdir(parents=True, exist_ok=True)
    d = copy.deepcopy(decision)
    trims: list[str] = []
    order = list(prefs.get("trim_order") or [])
    min_b = int(prefs.get("min_bullets_per_entry", 2))
    result = {"name": name, "trims": trims, "pages": None, "compiled": False, "over_one_page": False, "log": ""}
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        while True:
            tex = render(d, lib)
            pdf, pages, log = compile_tex(tex, tdp, name)
            result["log"] = log
            if pdf is None:
                (outdir / f"{name}.tex").write_text(tex, encoding="utf-8")
                result.update(compiled=False, pages=None, decision=d)
                return result
            if pages == 1 or not order:
                (outdir / f"{name}.tex").write_text(tex, encoding="utf-8")
                shutil.copy(pdf, outdir / f"{name}.pdf")
                result.update(compiled=True, pages=pages, decision=d, over_one_page=bool(pages and pages > 1))
                return result
            # over one page: apply the next trim that changes something
            while order:
                step = order.pop(0)
                if _apply_trim(d, step, min_b):
                    trims.append(step)
                    break
            else:
                (outdir / f"{name}.tex").write_text(tex, encoding="utf-8")
                shutil.copy(pdf, outdir / f"{name}.pdf")
                result.update(compiled=True, pages=pages, decision=d, over_one_page=bool(pages and pages > 1))
                return result
