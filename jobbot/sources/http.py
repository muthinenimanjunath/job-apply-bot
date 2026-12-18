from __future__ import annotations

import time

import requests

HEADERS = {"User-Agent": "jobbot/0.1 (personal job search tool)"}
_last_call = 0.0


def _throttle(min_interval: float) -> None:
    global _last_call
    wait = min_interval - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()


def get_json(url: str, params: dict | None = None, min_interval: float = 1.0):
    """GET with a polite delay between calls."""
    _throttle(min_interval)
    resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.json()


def post_json(url: str, body: dict, min_interval: float = 1.0):
    """POST a JSON body (Workday's job search is a POST), with the same polite delay."""
    _throttle(min_interval)
    resp = requests.post(url, json=body, headers={**HEADERS, "Accept": "application/json"}, timeout=30)
    resp.raise_for_status()
    return resp.json()
