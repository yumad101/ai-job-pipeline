"""Salary text → (min, max) annual USD."""
from __future__ import annotations

import re

_MONEY = re.compile(r"\$\s*(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*([kK])?")


def parse_salary(txt: str) -> tuple[int | None, int | None]:
    """Reads "$180,000 - $233,000", "$180K – $233K" and "$1.2k"-style amounts. Hourly rates are ignored."""
    nums = []
    for n, k in _MONEY.findall(txt or ""):
        v = float(n.replace(",", "")) * (1000 if k else 1)
        if v >= 10000:      # skips hourly rates and stray dollar figures
            nums.append(int(v))
    if not nums:
        return None, None
    return min(nums), max(nums) if len(nums) > 1 else None
