"""Lever public Postings API: https://github.com/lever/postings-api"""
from __future__ import annotations

from datetime import datetime, timezone

from ..models import Job
from .http import get_json

API = "https://api.lever.co/v0/postings/{company}"


def parse(company: str, data: list) -> list[Job]:
    jobs = []
    for j in data:
        cats = j.get("categories") or {}
        created = j.get("createdAt")
        posted = (datetime.fromtimestamp(created / 1000, tz=timezone.utc).isoformat()
                  if created else "")
        desc = j.get("descriptionPlain", "")
        for lst in j.get("lists", []) or []:
            desc += "\n" + lst.get("text", "") + "\n" + _strip(lst.get("content", ""))
        desc += "\n" + (j.get("additionalPlain") or "")
        jobs.append(Job(
            source="lever",
            company=company,
            job_id=j["id"],
            title=j.get("text", ""),
            location=cats.get("location", "") or ", ".join(cats.get("allLocations", []) or []),
            url=j.get("hostedUrl", ""),
            apply_url=j.get("applyUrl") or f"https://jobs.lever.co/{company}/{j['id']}/apply",
            description=desc.strip(),
            posted_at=posted,
            extra={"workplaceType": j.get("workplaceType", ""), "commitment": cats.get("commitment", "")},
        ))
    return jobs


def _strip(s: str) -> str:
    from ..text import html_to_text
    return html_to_text(s)


def fetch(company: str) -> list[Job]:
    return parse(company, get_json(API.format(company=company), params={"mode": "json"}))
