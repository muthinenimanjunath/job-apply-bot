from __future__ import annotations

import time

import requests

HEADERS = {"User-Agent": "jobbot/0.1 (personal job search tool)"}
_last_call = 0.0


def get_json(url: str, params: dict | None = None, min_interval: float = 1.0):
    """GET with a polite delay between calls."""
    global _last_call
    wait = min_interval - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
    _last_call = time.time()
    resp.raise_for_status()
    return resp.json()
