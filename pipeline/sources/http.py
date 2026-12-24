from __future__ import annotations

import random
import time

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0.0.0 Safari/537.36")
BROWSER_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update(BROWSER_HEADERS)
    return s


def get(s: requests.Session, url: str, *, params=None, timeout=30, headers=None, retries=1) -> requests.Response | None:
    for attempt in range(retries + 1):
        try:
            r = s.get(url, params=params, timeout=timeout, headers=headers)
        except requests.RequestException:
            r = None
        if r is not None and r.status_code == 200:
            return r
        if r is not None and r.status_code in (403, 404, 406, 410):
            return r
        if attempt < retries:
            time.sleep(2 + random.random() * 2)
    return r


def jitter(lo: float = 1.5, hi: float = 3.5) -> None:
    time.sleep(lo + random.random() * (hi - lo))
