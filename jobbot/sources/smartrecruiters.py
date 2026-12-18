"""SmartRecruiters public Posting API: https://developers.smartrecruiters.com/reference/v1listpostings

The company id is the part after jobs.smartrecruiters.com/ in a posting URL (e.g. `Visa`).
The list call has no descriptions, so each posting needs a second call. To stay polite and
fast, that call is only made for postings whose title passes your search filter (`keep`).
"""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .http import get_json

API = "https://api.smartrecruiters.com/v1/companies/{company}/postings"
PAGE = 100
MAX_PAGES = 20


def _location(loc: dict) -> str:
    text = loc.get("fullLocation") or ", ".join(
        p for p in (loc.get("city"), loc.get("region"), (loc.get("country") or "").upper()) if p)
    if loc.get("remote") and "remote" not in text.lower():
        text = f"{text} (Remote)" if text else "Remote"
    elif loc.get("hybrid") and "hybrid" not in text.lower():
        text = f"{text} (Hybrid)"
    return text


def _description(detail: dict) -> str:
    sections = ((detail.get("jobAd") or {}).get("sections") or {})
    parts = []
    for key in ("jobDescription", "qualifications", "additionalInformation"):
        sec = sections.get(key) or {}
        if sec.get("text"):
            parts.append((sec.get("title") or "") + "\n" + sec["text"])
    return html_to_text("\n".join(parts))


def parse(company: str, items: list[dict], details: dict[str, dict] | None = None) -> list[Job]:
    details = details or {}
    jobs = []
    for p in items:
        pid = str(p["id"])
        d = details.get(pid, {})
        url = d.get("postingUrl") or f"https://jobs.smartrecruiters.com/{company}/{pid}"
        jobs.append(Job(
            source="smartrecruiters",
            company=company,
            job_id=pid,
            title=p.get("name", ""),
            location=_location(p.get("location") or {}),
            url=url,
            apply_url=d.get("applyUrl") or url,
            description=_description(d),
            posted_at=p.get("releasedDate", ""),
            extra={"workplaceType": "remote" if (p.get("location") or {}).get("remote") else ""},
        ))
    return jobs


def fetch(company: str, keep=None) -> list[Job]:
    items: list[dict] = []
    for page in range(MAX_PAGES):
        data = get_json(API.format(company=company), params={"limit": PAGE, "offset": page * PAGE})
        batch = data.get("content", [])
        items.extend(batch)
        if len(batch) < PAGE or len(items) >= data.get("totalFound", 0):
            break
    if keep:
        items = [p for p in items if keep(p.get("name", ""))]
    details = {}
    for p in items:
        try:
            details[str(p["id"])] = get_json(f"{API.format(company=company)}/{p['id']}")
        except Exception:
            pass  # keep the posting; it just scores without a description
    return parse(company, items, details)
