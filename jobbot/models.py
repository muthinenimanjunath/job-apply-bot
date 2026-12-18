"""Shared data structures."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Job:
    source: str            # greenhouse | lever | ashby | workable | smartrecruiters | workday
    company: str           # board token / company slug
    job_id: str
    title: str
    location: str
    url: str               # public posting URL
    apply_url: str         # URL of the application form
    description: str = ""  # plain text
    posted_at: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source}:{self.company}:{self.job_id}"
