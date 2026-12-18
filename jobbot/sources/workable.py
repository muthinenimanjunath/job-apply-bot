"""Workable public jobs feed (no key needed): https://www.workable.com/api/accounts/<slug>?details=true

The slug is the part after apply.workable.com/ in the company's careers URL.
"""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .http import get_json

API = "https://www.workable.com/api/accounts/{slug}"


def _location(j: dict) -> str:
    loc = j.get("location") or {}
    if isinstance(loc, dict) and loc.get("location_str"):
        text = loc["location_str"]
    else:
        parts = [j.get("city"), j.get("state"), j.get("country")]
        if isinstance(loc, dict):
            parts = parts if any(parts) else [loc.get("city"), loc.get("region"), loc.get("country")]
        text = ", ".join(p for p in parts if p)
    others = [l for l in (j.get("locations") or [])[1:] if isinstance(l, dict)]
    for extra in others:
        bits = ", ".join(b for b in (extra.get("city"), extra.get("region"), extra.get("country")) if b)
        if bits and bits not in text:
            text = f"{text}; {bits}" if text else bits
    remote = j.get("telecommuting") or (j.get("workplace_type") or "").lower() == "remote" \
        or (isinstance(loc, dict) and loc.get("telecommuting"))
    if remote and "remote" not in text.lower():
        text = f"{text} (Remote)" if text else "Remote"
    return text


def parse(slug: str, data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        code = j.get("shortcode") or j.get("id")
        if not code:
            continue
        url = j.get("url") or j.get("shortlink") or f"https://apply.workable.com/{slug}/j/{code}/"
        desc = (j.get("description") or "") + "\n" + (j.get("requirements") or "") + "\n" + \
               (j.get("benefits") or "")
        jobs.append(Job(
            source="workable",
            company=slug,
            job_id=str(code),
            title=j.get("title", ""),
            location=_location(j),
            url=url,
            apply_url=j.get("application_url") or f"https://apply.workable.com/{slug}/j/{code}/apply/",
            description=html_to_text(desc),
            posted_at=j.get("published_on") or j.get("created_at") or "",
            extra={"workplaceType": j.get("workplace_type") or ""},
        ))
    return jobs


def fetch(slug: str, keep=None) -> list[Job]:
    return parse(slug, get_json(API.format(slug=slug), params={"details": "true"}))
