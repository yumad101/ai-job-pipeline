from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any


def slugify(s: str, maxlen: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    return s[:maxlen].strip("-") or "x"


_TITLE_NOISE = re.compile(
    r"\b(new grad(uate)?|entry[- ]level|early career|20\d\d( start( dates?)?)?|remote|hybrid|onsite|on-site|"
    r"\(.*?\)|\[.*?\]|us|usa|united states)\b",
    re.I,
)


def normalize_title(t: str) -> str:
    t = _TITLE_NOISE.sub(" ", t or "")
    t = re.sub(r"[^a-z0-9 ]+", " ", t.lower())
    t = re.sub(r"\b(i|ii|iii|iv|1|2|3)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def normalize_location(loc: str) -> str:
    loc = (loc or "").lower()
    if "remote" in loc:
        return "remote"
    loc = re.sub(r"\b(ca|california|united states|usa|us|metropolitan area|area)\b", " ", loc)
    loc = re.sub(r"[^a-z ]+", " ", loc)
    return re.sub(r"\s+", " ", loc).strip() or "unknown"


def canonical_key(company: str, title: str, location: str) -> str:
    return f"{slugify(company)}|{normalize_title(title)}|{normalize_location(location)}"


def jd_hash(text: str) -> str:
    t = re.sub(r"\s+", " ", (text or "").lower())[:2000]
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


@dataclass
class JobCandidate:
    source: str                       # linkedin | greenhouse | lever | ashby | hn | yc | adzuna
    source_id: str
    company: str
    title: str
    location: str = ""
    url: str = ""                     # posting page
    apply_url: str = ""               # best known application link
    posted_at: str | None = None      # ISO 8601 UTC, None if unknown
    remote: bool = False
    salary_min: int | None = None
    salary_max: int | None = None
    applicants: str = ""
    criteria: dict[str, str] = field(default_factory=dict)
    jd_text: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return f"{self.source}:{self.source_id}"

    @property
    def company_slug(self) -> str:
        return slugify(self.company)

    @property
    def canonical_key(self) -> str:
        return canonical_key(self.company, self.title, self.location)

    @property
    def jd_hash(self) -> str:
        return jd_hash(self.jd_text)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(id=self.id, company_slug=self.company_slug,
                 canonical_key=self.canonical_key, jd_hash=self.jd_hash)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "JobCandidate":
        keys = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in keys})
