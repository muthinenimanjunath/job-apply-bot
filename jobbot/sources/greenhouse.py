"""Greenhouse public Job Board API: https://developers.greenhouse.io/job-board.html"""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .http import get_json

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


def parse(token: str, data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        url = j.get("absolute_url", "")
        jobs.append(Job(
            source="greenhouse",
            company=token,
            job_id=str(j["id"]),
            title=j.get("title", ""),
            location=(j.get("location") or {}).get("name", ""),
            url=url,
            # Many companies embed Greenhouse on their own site; the hosted form is always here:
            apply_url=f"https://job-boards.greenhouse.io/{token}/jobs/{j['id']}",
            description=html_to_text(j.get("content", "")),
            posted_at=j.get("updated_at", ""),
        ))
    return jobs


def fetch(token: str) -> list[Job]:
    return parse(token, get_json(API.format(token=token), params={"content": "true"}))
