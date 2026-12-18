"""Ashby public Job Posting API: https://developers.ashbyhq.com/docs/public-job-posting-api"""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .http import get_json

API = "https://api.ashbyhq.com/posting-api/job-board/{name}"


def parse(name: str, data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        loc = j.get("location", "")
        if j.get("isRemote"):
            loc = f"{loc} (Remote)" if loc else "Remote"
        jobs.append(Job(
            source="ashby",
            company=name,
            job_id=j["id"],
            title=j.get("title", ""),
            location=loc,
            url=j.get("jobUrl", ""),
            apply_url=j.get("applyUrl") or (j.get("jobUrl", "").rstrip("/") + "/application"),
            description=j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml", "")),
            posted_at=j.get("publishedAt", ""),
        ))
    return jobs


def fetch(name: str) -> list[Job]:
    return parse(name, get_json(API.format(name=name)))
