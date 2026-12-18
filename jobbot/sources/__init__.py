"""Job sources. Each uses the platform's public job-board feed (no scraping, no login)."""
from __future__ import annotations

import logging
from typing import Callable

from ..models import Job
from . import ashby, greenhouse, lever, smartrecruiters, workable, workday

log = logging.getLogger(__name__)

FETCHERS = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "workable": workable.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workday": workday.fetch,
}
# Sources whose list call has no descriptions: they fetch details only for titles `keep` accepts.
NEEDS_TITLE_FILTER = {"smartrecruiters", "workday"}


def fetch_all(companies: dict[str, list[str]], keep: Callable[[str], bool] | None = None,
              terms: list[str] | None = None) -> list[Job]:
    """companies = {"greenhouse": ["shopify", ...], "lever": [...], "workday": ["https://..."]}

    keep(title) -> bool lets expensive sources skip obviously irrelevant postings.
    terms are search phrases for sources that support server-side search (Workday).
    """
    jobs: list[Job] = []
    for source, slugs in (companies or {}).items():
        fetch = FETCHERS.get(source)
        if fetch is None:
            log.warning("Unknown source %r, skipping (supported: %s)", source, ", ".join(FETCHERS))
            continue
        for slug in slugs or []:
            try:
                if source == "workday":
                    found = fetch(slug, keep=keep, terms=terms)
                elif source in NEEDS_TITLE_FILTER:
                    found = fetch(slug, keep=keep)
                else:
                    found = fetch(slug)
                log.info("%s/%s: %d postings", source, slug, len(found))
                jobs.extend(found)
            except Exception as exc:  # one bad board shouldn't stop the run
                log.warning("%s/%s failed: %s", source, slug, exc)
    return jobs
