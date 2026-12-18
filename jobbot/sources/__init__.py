"""Job sources. Each uses the platform's public job-board API (no scraping, no login)."""
from __future__ import annotations

import logging

from ..models import Job
from . import ashby, greenhouse, lever

log = logging.getLogger(__name__)

FETCHERS = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
}


def fetch_all(companies: dict[str, list[str]]) -> list[Job]:
    """companies = {"greenhouse": ["shopify", ...], "lever": [...], "ashby": [...]}"""
    jobs: list[Job] = []
    for source, slugs in (companies or {}).items():
        fetch = FETCHERS.get(source)
        if fetch is None:
            log.warning("Unknown source %r, skipping", source)
            continue
        for slug in slugs or []:
            try:
                found = fetch(slug)
                log.info("%s/%s: %d postings", source, slug, len(found))
                jobs.extend(found)
            except Exception as exc:  # one bad board shouldn't stop the run
                log.warning("%s/%s failed: %s", source, slug, exc)
    return jobs
