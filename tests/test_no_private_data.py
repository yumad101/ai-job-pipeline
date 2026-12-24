"""Public-repo guard: no file in this repo may carry contact details, keys or private ids.

Scans every file git tracks (plus new files git does not ignore yet, so a leak is caught before `git add`)
for generic patterns. The owner's literal private values are checked separately by the local-only
`scripts/check-private.sh`, which reads a list that is never committed.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_EMAIL_DOMAINS = ("example.com", "users.noreply.github.com")

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
PATTERNS = {
    "us_phone": re.compile(r"(?<![\w.])(?:\+?1[\s.-]?)?\(?[2-9]\d{2}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w])"
                           r"|(?<![\w])\+1[2-9]\d{9}(?!\d)"),
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}"),
    "supabase_secret_key": re.compile(r"sb_(?:secret|publishable)_[A-Za-z0-9_-]{8,}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
    "routine_trigger_id": re.compile(r"trig_[A-Za-z0-9]{10,}"),
    # a Supabase project ref is 20 random lower-case letters; real words of that length are allow-listed below
    "supabase_project_ref": re.compile(r"(?<![A-Za-z0-9])(?!(?:finalizationregistry)(?![a-z]))[a-z]{20}(?![A-Za-z0-9])"),
    "google_sheet_url": re.compile(r"docs\.google\.com/spreadsheets/d/"),
    "service_account": re.compile(r"iam\.gserviceaccount\.com"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"),
}


def repo_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, check=True).stdout.decode()
    return [ROOT / p for p in out.split("\0") if p and (ROOT / p).is_file()]


BINARY_SUFFIXES = {".png"}   # compressed bytes: pattern hits there are noise; screenshots are reviewed by eye


def _pdf_text(p: Path) -> str:
    from pypdf import PdfReader
    try:
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)
    except Exception:
        return ""


def _text(p: Path) -> str:
    if p.suffix.lower() == ".pdf":           # PDF streams are compressed; scan the extracted text instead
        return _pdf_text(p)
    if p.suffix.lower() in BINARY_SUFFIXES:
        return ""
    return p.read_bytes().decode("utf-8", errors="ignore")


def _hits(rx: re.Pattern, keep=lambda m: True) -> list[str]:
    found = []
    for p in repo_files():
        for n, line in enumerate(_text(p).splitlines(), 1):
            if any(keep(m) for m in rx.finditer(line)):
                found.append(f"{p.relative_to(ROOT)}:{n}")
    return found


def _email_not_allowed(m: re.Match) -> bool:
    domain = m.group(1).lower()
    return not any(domain == d or domain.endswith("." + d) for d in ALLOWED_EMAIL_DOMAINS)


def test_scan_sees_the_repo():
    names = {p.relative_to(ROOT).as_posix() for p in repo_files()}
    assert "pipeline/run.py" in names and "tests/test_no_private_data.py" in names


def test_no_real_email_addresses():
    hits = _hits(EMAIL, _email_not_allowed)
    assert not hits, f"email addresses outside {ALLOWED_EMAIL_DOMAINS}: {hits[:20]}"


@pytest.mark.parametrize("name", sorted(PATTERNS))
def test_no_private_pattern(name):
    hits = _hits(PATTERNS[name])
    assert not hits, f"{name} found at {hits[:20]}"


# The patterns must actually catch what they are for. Samples are assembled at run time so this file
# never contains a match itself.
SAMPLES = {
    "us_phone": ["(415) 555-" + "0134", "415.555." + "0134", "+1" + "4155550134", "415-555-" + "0134"],
    "anthropic_key": ["sk-" + "ant-api03-abcdefghij"],
    "supabase_secret_key": ["sb_" + "secret_abcdefghijkl", "sb_" + "publishable_abcdefghijkl"],
    "jwt": ["eyJ" + "hbGciOiJIUzI1.eyJ" + "zdWIiOiIxMjM0.sig"],
    "routine_trigger_id": ["trig_" + "01AbCdEfGhIjKl"],
    "supabase_project_ref": ["https://" + "abcdefghij" + "klmnopqrst" + ".supabase.co"],
    "google_sheet_url": ["https://docs.google.com/" + "spreadsheets/d/abc"],
    "service_account": ["bot" + "@proj.iam." + "gserviceaccount.com"],
    "private_key_block": ["-----BEGIN " + "PRIVATE KEY-----"],
}


@pytest.mark.parametrize("name", sorted(PATTERNS))
def test_patterns_catch_samples(name):
    for s in SAMPLES[name]:
        assert PATTERNS[name].search(s), f"{name} missed {s!r}"


def test_email_rule_allows_only_placeholders():
    assert not _email_not_allowed(EMAIL.search("alex.rivera" + "@example.com"))
    assert not _email_not_allowed(EMAIL.search("123+someone" + "@users.noreply." + "github.com"))
    assert _email_not_allowed(EMAIL.search("someone" + "@gmail.com"))
    assert _email_not_allowed(EMAIL.search("someone" + "@example.com.evil.io"))


def test_pdf_text_is_scanned():
    pdfs = [p for p in repo_files() if p.suffix.lower() == ".pdf"]
    assert pdfs and any("Alex Rivera" in _text(p) for p in pdfs)
