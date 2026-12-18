"""Workday career sites (used by most Canadian banks, insurers and large employers).

Workday has no documented public API, but every *.myworkdayjobs.com career site loads its jobs
from the same JSON endpoints the site itself uses, with no login:
    POST https://<tenant>.<wdN>.myworkdayjobs.com/wday/cxs/<tenant>/<site>/jobs
    GET  https://<tenant>.<wdN>.myworkdayjobs.com/wday/cxs/<tenant>/<site>/job/...

In config, list the career site URL as you see it in your browser, e.g.
    https://rbc.wd3.myworkdayjobs.com/RBCGLOBAL1

Workday applications need an account with each employer, so the bot fetches and scores these
jobs but opens the application in your browser for you to finish.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from ..models import Job
from ..text import html_to_text
from .http import get_json, post_json

PAGE = 20
MAX_PAGES = 25
_LOCALE = re.compile(r"^[a-z]{2}-[A-Z]{2}$")


def parse_site(site_url: str) -> tuple[str, str, str]:
    """'https://rbc.wd3.myworkdayjobs.com/en-US/RBCGLOBAL1/...' -> (host, tenant, site)"""
    url = site_url if "://" in site_url else "https://" + site_url
    u = urlparse(url)
    host = u.netloc
    if not host.endswith(".myworkdayjobs.com"):
        raise ValueError(f"not a myworkdayjobs.com URL: {site_url}")
    parts = [p for p in u.path.split("/") if p]
    if parts and _LOCALE.match(parts[0]):
        parts = parts[1:]
    if not parts:
        raise ValueError(f"career site name missing from {site_url} (expected .../<SiteName>)")
    return host, host.split(".")[0], parts[0]


def parse(site_url: str, postings: list[dict], details: dict[str, dict] | None = None) -> list[Job]:
    host, tenant, site = parse_site(site_url)
    details = details or {}
    jobs = []
    for p in postings:
        path = p.get("externalPath") or ""
        if not path:
            continue
        info = (details.get(path) or {}).get("jobPostingInfo") or {}
        url = info.get("externalUrl") or f"https://{host}/{site}{path}"
        req = path.rsplit("_", 1)[-1]  # e.g. ".../Data-Analyst_R-0123" -> "R-0123"; stable across runs
        location = info.get("location") or p.get("locationsText", "")
        extra_locs = info.get("additionalLocations") or []
        if extra_locs:
            location = "; ".join([location, *extra_locs])
        remote = (info.get("remoteType") or p.get("remoteType") or "")
        jobs.append(Job(
            source="workday",
            company=f"{tenant}/{site}",
            job_id=str(req or path),
            title=info.get("title") or p.get("title", ""),
            location=f"{location} ({remote})" if remote and remote.lower() not in location.lower() else location,
            url=url,
            apply_url=url.rstrip("/") + "/apply",
            description=html_to_text(info.get("jobDescription", "")),
            posted_at=info.get("startDate") or p.get("postedOn", ""),
            extra={"workplaceType": remote.lower()},
        ))
    return jobs


def fetch(site_url: str, keep=None, terms: list[str] | None = None) -> list[Job]:
    """Search the site once per term (your `search.titles`), so big employers with thousands of
    openings take a few calls rather than hundreds."""
    host, tenant, site = parse_site(site_url)
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    found: dict[str, dict] = {}
    for term in (terms or [""]):
        for page in range(MAX_PAGES):
            data = post_json(f"{api}/jobs", {"appliedFacets": {}, "limit": PAGE,
                                             "offset": page * PAGE, "searchText": term})
            batch = data.get("jobPostings", []) or []
            for p in batch:
                if p.get("externalPath"):
                    found.setdefault(p["externalPath"], p)
            if len(batch) < PAGE or (page + 1) * PAGE >= (data.get("total") or 0):
                break
    postings = [p for p in found.values() if not keep or keep(p.get("title", ""))]
    details = {}
    for p in postings:
        try:
            details[p["externalPath"]] = get_json(api + p["externalPath"])
        except Exception:
            pass
    return parse(site_url, postings, details)
